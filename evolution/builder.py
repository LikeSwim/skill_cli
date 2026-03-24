from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from app.config import ExperimentConfig, default_repo_root
from ci.report import load_jsonl, load_structured_file
from core.types import FailureCase, PatchArtifact, Proposal
from llm.client import BaseLLMClient
from llm.schemas import BuilderPatchPlanSchema


def _read_prompt(prompt_path: Path) -> str:
    return prompt_path.read_text(encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    payload = "\n".join(json.dumps(row, ensure_ascii=True) for row in rows)
    if payload:
        payload += "\n"
    path.write_text(payload, encoding="utf-8")


def _write_structured(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")


def _append_skill_note(skill_doc: Path, marker: str, lines: list[str]) -> None:
    current = skill_doc.read_text(encoding="utf-8")
    if marker in current:
        return
    addition = "\n".join(["", "## Evolution Update", marker, *lines, ""])
    skill_doc.write_text(current.rstrip() + addition, encoding="utf-8")


def _append_jsonl_case(path: Path, case: dict[str, Any], case_id: str) -> None:
    rows = load_jsonl(path)
    if any(row.get("id") == case_id for row in rows):
        return
    rows.append(case)
    _write_jsonl(path, rows)


def _append_property_rules(path: Path, rules: list[dict[str, Any]]) -> None:
    payload = load_structured_file(path)
    properties = payload.setdefault("properties", [])
    existing_names = {rule["name"] for rule in properties}
    for rule in rules:
        if rule["name"] not in existing_names:
            properties.append(rule)
    _write_structured(path, payload)


def _toggle_flag(path: Path, from_text: str, to_text: str) -> None:
    current = path.read_text(encoding="utf-8")
    if from_text in current:
        path.write_text(current.replace(from_text, to_text), encoding="utf-8")


def _numeric_defaults(failure: FailureCase) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    test_input = {
        "context": failure.context,
        "field": failure.metadata["field"],
        "period": failure.metadata.get("period"),
        "expected_unit": failure.metadata.get("unit"),
    }
    expected = {
        "value": str(failure.ground_truth),
        "unit": failure.metadata.get("unit"),
        "period": failure.metadata.get("period"),
    }
    return (
        [{"id": f"{failure.sample_id}_mre", "input": test_input, "expected": expected}],
        [
            {
                "name": f"{failure.sample_id}_source_span_nonempty",
                "type": "field_nonempty",
                "case": test_input,
                "field": "source_span",
            },
            {
                "name": f"{failure.sample_id}_period_alignment",
                "type": "equality",
                "case": test_input,
                "field": "period",
                "value": failure.metadata.get("period"),
            },
            {
                "name": f"{failure.sample_id}_unit_match",
                "type": "equality",
                "case": test_input,
                "field": "unit",
                "value": failure.metadata.get("unit"),
            },
        ],
        [
            {"id": f"{failure.sample_id}_regression", "input": test_input, "expected": expected},
            {
                "id": f"{failure.sample_id}_stable_period",
                "input": {
                    "context": "Headline inflation was 2.4 percent in May and 2.6 percent in June.",
                    "field": "headline inflation",
                    "period": "June",
                    "expected_unit": "percent",
                },
                "expected": {"value": "2.6", "unit": "percent", "period": "June"},
            },
        ],
    )


def _timeseries_defaults(failure: FailureCase) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    test_input = {"question": failure.question, "metadata": failure.metadata}
    expected = {"answer": str(failure.ground_truth)}
    property_rules = [
        {
            "name": f"{failure.sample_id}_intermediate_keys",
            "type": "intermediate_contains",
            "case": test_input,
            "keys": ["operation", "inputs", "result"],
        },
        {
            "name": f"{failure.sample_id}_approx_answer",
            "type": "approx_numeric",
            "case": test_input,
            "field": "answer",
            "value": float(str(failure.ground_truth)),
            "tolerance": float(failure.metadata.get("tolerance", 1e-3)),
        },
    ]
    if failure.metadata.get("operation") == "growth_rate":
        property_rules.append(
            {
                "name": f"{failure.sample_id}_growth_formula",
                "type": "growth_formula_check",
                "case": test_input,
                "field": "intermediate.result",
                "tolerance": float(failure.metadata.get("tolerance", 1e-4)),
            }
        )
    else:
        property_rules.append(
            {
                "name": f"{failure.sample_id}_inflation_formula",
                "type": "inflation_formula_check",
                "case": test_input,
                "field": "intermediate.result",
                "tolerance": float(failure.metadata.get("tolerance", 1e-4)),
            }
        )
    return (
        [{"id": f"{failure.sample_id}_mre", "input": test_input, "expected": expected}],
        property_rules,
        [
            {"id": f"{failure.sample_id}_regression", "input": test_input, "expected": expected},
            {
                "id": f"{failure.sample_id}_stable_inflation",
                "input": {
                    "question": "What is the real value after inflation adjustment?",
                    "metadata": {
                        "operation": "inflation_adjust",
                        "nominal": 120.0,
                        "cpi_base": 110.0,
                        "cpi_current": 120.0,
                        "tolerance": 1e-4,
                    },
                },
                "expected": {"answer": "110.0000"},
            },
        ],
    )


def _search_persistence_defaults(
    failure: FailureCase,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    test_input = {
        "question": failure.question,
        "retrievals": failure.retrievals or [],
        "metadata": failure.metadata,
    }
    expected = {"should_conclude": False}
    property_rules = [
        {
            "name": f"{failure.sample_id}_insufficient_evidence_blocks_conclusion",
            "type": "evidence_threshold_check",
            "case": test_input,
        },
        {
            "name": f"{failure.sample_id}_must_search_again",
            "type": "contains_action",
            "case": test_input,
            "value": "search_again",
        },
    ]
    retrievals = failure.retrievals or []
    if failure.metadata.get("requires_multi_hop") or any(
        "rumor" in item.get("text", "").lower() or "blog" in item.get("text", "").lower()
        for item in retrievals
    ):
        property_rules.append(
            {
                "name": f"{failure.sample_id}_multi_hop_requires_search_extension",
                "type": "contains_action",
                "case": test_input,
                "value": "expand_query",
            }
        )
    if failure.metadata.get("has_conflict"):
        property_rules.append(
            {
                "name": f"{failure.sample_id}_conflict_requires_no_conclusion",
                "type": "conflict_requires_no_conclusion",
                "case": test_input,
            }
        )
    return (
        [{"id": f"{failure.sample_id}_mre", "input": test_input, "expected": expected}],
        property_rules,
        [
            {"id": f"{failure.sample_id}_regression", "input": test_input, "expected": expected},
            {
                "id": f"{failure.sample_id}_stable_conclusion",
                "input": {
                    "question": "Can the claim be concluded now?",
                    "retrievals": [
                        {"source": "doc_a", "text": "Answer: Harborview", "reliability": 0.91},
                        {"source": "doc_b", "text": "Answer: Harborview", "reliability": 0.88},
                        {"source": "doc_c", "text": "Answer: Harborview", "reliability": 0.83},
                    ],
                    "metadata": {
                        "requires_multi_hop": False,
                        "has_conflict": False,
                        "min_sources_needed": 2,
                        "query_aliases": ["harborview"],
                    },
                },
                "expected": {"should_conclude": True},
            },
        ],
    )


def _source_verification_defaults(
    failure: FailureCase,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    test_input = {
        "question": failure.question,
        "retrievals": failure.retrievals or [],
        "metadata": failure.metadata,
    }
    expected = {
        "verification_passed": True,
        "answer_candidate": str(failure.ground_truth),
    }
    property_rules = [
        {
            "name": f"{failure.sample_id}_low_reliability_source_not_preferred",
            "type": "preferred_source_reliability_check",
            "case": test_input,
        },
    ]
    if failure.metadata.get("has_conflict"):
        property_rules.append(
            {
                "name": f"{failure.sample_id}_conflict_requires_verification",
                "type": "verification_required_check",
                "case": test_input,
            }
        )
    return (
        [{"id": f"{failure.sample_id}_mre", "input": test_input, "expected": expected}],
        property_rules,
        [
            {"id": f"{failure.sample_id}_regression", "input": test_input, "expected": expected},
            {
                "id": f"{failure.sample_id}_stable_high_reliability",
                "input": {
                    "question": "Which company won the award?",
                    "retrievals": [
                        {"source": "wire_a", "text": "Answer: Northbridge", "reliability": 0.95},
                        {"source": "wire_b", "text": "Answer: Northbridge", "reliability": 0.91},
                        {"source": "blog_c", "text": "Answer: Southport", "reliability": 0.35},
                    ],
                    "metadata": {
                        "requires_multi_hop": False,
                        "has_conflict": True,
                        "min_sources_needed": 2,
                        "query_aliases": ["award winner"],
                    },
                },
                "expected": {"verification_passed": True, "answer_candidate": "Northbridge"},
            },
        ],
    )


def _rule_plan(failure: FailureCase, proposal: Proposal) -> BuilderPatchPlanSchema:
    if proposal.target_skill == "numeric_extraction":
        defaults = _numeric_defaults(failure)
    elif proposal.target_skill == "economic_timeseries_analysis":
        defaults = _timeseries_defaults(failure)
    elif proposal.target_skill == "search_persistence":
        defaults = _search_persistence_defaults(failure)
    else:
        defaults = _source_verification_defaults(failure)
    return BuilderPatchPlanSchema(
        mode="rule",
        skill_md_append=[f"- Intended fix: {proposal.intended_fix}"],
        script_patch_notes=[proposal.intended_fix],
        new_mre_cases=defaults[0],
        new_property_specs=defaults[1],
        new_regression_cases=defaults[2],
    )


def _llm_plan(
    proposal: Proposal,
    failure_case: FailureCase,
    config: ExperimentConfig,
    llm_client: BaseLLMClient,
) -> BuilderPatchPlanSchema:
    prompts_dir = config.repo_root / "llm" / "prompts"
    system_prompt = _read_prompt(prompts_dir / "builder_system.txt")
    user_prompt = _read_prompt(prompts_dir / "builder_user.txt").format(
        proposal_json=json.dumps(asdict(proposal), ensure_ascii=True, default=str),
        failure_json=json.dumps(asdict(failure_case), ensure_ascii=True, default=str),
    )
    return BuilderPatchPlanSchema.from_dict(
        llm_client.generate_json(system_prompt, user_prompt, "BuilderPatchPlanSchema")
    )


def _apply_script_patch(skill_name: str, skill_script: Path) -> None:
    if skill_name == "numeric_extraction":
        _toggle_flag(skill_script, "ENABLE_FIELD_MATCH = False", "ENABLE_FIELD_MATCH = True")
        _toggle_flag(skill_script, "ENABLE_PERIOD_MATCH = False", "ENABLE_PERIOD_MATCH = True")
        _toggle_flag(
            skill_script,
            "ENABLE_EXPECTED_UNIT_RECOVERY = False",
            "ENABLE_EXPECTED_UNIT_RECOVERY = True",
        )
        return
    if skill_name == "economic_timeseries_analysis":
        _toggle_flag(skill_script, "USE_CORRECT_GROWTH_FORMULA = False", "USE_CORRECT_GROWTH_FORMULA = True")
        _toggle_flag(skill_script, "ALIGN_BY_PERIOD = False", "ALIGN_BY_PERIOD = True")
        _toggle_flag(
            skill_script,
            "USE_CORRECT_INFLATION_FORMULA = False",
            "USE_CORRECT_INFLATION_FORMULA = True",
        )
        return
    if skill_name == "search_persistence":
        _toggle_flag(skill_script, "ENFORCE_MIN_SOURCE_GUARD = False", "ENFORCE_MIN_SOURCE_GUARD = True")
        _toggle_flag(skill_script, "EXTEND_MULTI_HOP_SEARCH = False", "EXTEND_MULTI_HOP_SEARCH = True")
        _toggle_flag(skill_script, "BLOCK_CONFLICT_CONCLUSION = False", "BLOCK_CONFLICT_CONCLUSION = True")
        return
    if skill_name == "source_verification":
        _toggle_flag(
            skill_script,
            "PREFER_HIGH_RELIABILITY_SOURCES = False",
            "PREFER_HIGH_RELIABILITY_SOURCES = True",
        )
        _toggle_flag(
            skill_script,
            "REQUIRE_MULTI_SOURCE_SUPPORT = False",
            "REQUIRE_MULTI_SOURCE_SUPPORT = True",
        )
        _toggle_flag(
            skill_script,
            "BLOCK_UNRESOLVED_CONFLICT = False",
            "BLOCK_UNRESOLVED_CONFLICT = True",
        )
        return
    _toggle_flag(skill_script, "USE_CORRECT_GROWTH_FORMULA = False", "USE_CORRECT_GROWTH_FORMULA = True")
    _toggle_flag(skill_script, "ALIGN_BY_PERIOD = False", "ALIGN_BY_PERIOD = True")
    _toggle_flag(
        skill_script,
        "USE_CORRECT_INFLATION_FORMULA = False",
        "USE_CORRECT_INFLATION_FORMULA = True",
    )


def _write_patch_from_plan(
    proposal: Proposal,
    failure_case: FailureCase,
    plan: BuilderPatchPlanSchema,
    repo_root: Path,
    mode: str,
) -> PatchArtifact:
    file_paths = [repo_root / relative_path for relative_path in proposal.target_files]
    backup_contents = {str(path): path.read_text(encoding="utf-8") for path in file_paths}
    skill_dir = repo_root / "skills" / proposal.target_skill
    skill_doc = skill_dir / "SKILL.md"
    skill_script = skill_dir / "scripts" / "skill.py"
    mre_path = skill_dir / "tests" / "mre_cases.jsonl"
    property_path = skill_dir / "tests" / "property_specs.yaml"
    regression_path = skill_dir / "tests" / "regression_bucket.jsonl"

    _append_skill_note(
        skill_doc,
        f"- handled {failure_case.sample_id} ({proposal.failure_family})",
        [*plan.skill_md_append, f"- Intended fix: {proposal.intended_fix}"],
    )
    _apply_script_patch(proposal.target_skill, skill_script)

    if proposal.target_skill == "numeric_extraction":
        defaults = _numeric_defaults(failure_case)
    elif proposal.target_skill == "economic_timeseries_analysis":
        defaults = _timeseries_defaults(failure_case)
    elif proposal.target_skill == "search_persistence":
        defaults = _search_persistence_defaults(failure_case)
    else:
        defaults = _source_verification_defaults(failure_case)
    mre_cases = plan.new_mre_cases or defaults[0]
    property_rules = plan.new_property_specs or defaults[1]
    regression_cases = plan.new_regression_cases or defaults[2]

    for case in mre_cases:
        _append_jsonl_case(mre_path, case, case["id"])
    _append_property_rules(property_path, property_rules)
    for case in regression_cases:
        _append_jsonl_case(regression_path, case, case["id"])

    return PatchArtifact(
        proposal_id=proposal.proposal_id,
        mode=mode,
        skill_name=proposal.target_skill,
        changed_files=[str(path) for path in file_paths],
        summary=(
            f"Updated {proposal.target_skill}; modified constraint `{proposal.failure_family}`; "
            f"added test assets (mre={len(mre_cases)}, property={len(property_rules)}, regression={len(regression_cases)})"
        ),
        backup_contents=backup_contents,
    )


def build_patch(
    proposal: Proposal,
    failure_case: FailureCase,
    repo_root: Path | None = None,
    config: ExperimentConfig | None = None,
    llm_client: BaseLLMClient | None = None,
) -> PatchArtifact:
    repo_root = (repo_root or default_repo_root()).resolve()
    config = config or ExperimentConfig()
    if not config.use_llm_builder or llm_client is None:
        return _write_patch_from_plan(
            proposal,
            failure_case,
            _rule_plan(failure_case, proposal),
            repo_root,
            mode="rule",
        )

    try:
        plan = _llm_plan(proposal, failure_case, config, llm_client)
        return _write_patch_from_plan(proposal, failure_case, plan, repo_root, mode="llm")
    except Exception:
        return _write_patch_from_plan(
            proposal,
            failure_case,
            _rule_plan(failure_case, proposal),
            repo_root,
            mode="fallback_rule",
        )


def revert_patch(artifact: PatchArtifact) -> None:
    for path_str, content in artifact.backup_contents.items():
        Path(path_str).write_text(content, encoding="utf-8")
