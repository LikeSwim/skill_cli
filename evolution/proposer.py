from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from app.config import ExperimentConfig
from core.types import FailureCase, Proposal, SkillRef
from llm.client import BaseLLMClient
from llm.schemas import ProposalSchema


def _read_prompt(prompt_path: Path) -> str:
    return prompt_path.read_text(encoding="utf-8")


def _numeric_failure_family(failure: FailureCase) -> str:
    expected_unit = failure.metadata.get("unit")
    predicted_unit = failure.prediction.get("unit") if isinstance(failure.prediction, dict) else None
    predicted_period = failure.prediction.get("period") if isinstance(failure.prediction, dict) else None
    if expected_unit and predicted_unit not in (expected_unit,):
        return "missing_unit"
    if failure.metadata.get("period") and predicted_period != failure.metadata.get("period"):
        return "wrong_period"
    return "wrong_field"


def _timeseries_failure_family(failure: FailureCase) -> str:
    metadata = failure.metadata
    if metadata.get("operation") == "inflation_adjust":
        return "wrong_inflation_adjustment"
    series = metadata.get("series", [])
    if series and metadata.get("start_period") and metadata.get("end_period"):
        if series[0].get("period") != metadata.get("start_period") or series[-1].get("period") != metadata.get("end_period"):
            return "bad_alignment"
    return "wrong_growth_formula"


def _search_failure_family(failure: FailureCase) -> str:
    if failure.failure_type in {"early_stop", "no_query_expansion"}:
        return failure.failure_type
    return "insufficient_search_depth"


def _verification_failure_family(failure: FailureCase) -> str:
    if failure.failure_type in {
        "ignored_conflict",
        "single_source_answering",
        "trusted_low_reliability_source",
    }:
        return failure.failure_type
    return "single_source_answering"


def rule_based_proposal(
    failure: FailureCase,
    history: list[str],
    skill_inventory: list[SkillRef],
    mode: str = "rule",
) -> Proposal:
    del history, skill_inventory
    if failure.task_type == "numeric_extraction":
        failure_family = _numeric_failure_family(failure)
        intended_fix = {
            "missing_unit": "Recover or prefer candidates using the expected unit.",
            "wrong_period": "Bias candidate selection toward the requested period.",
            "wrong_field": "Bias candidate selection toward the requested field tokens.",
        }[failure_family]
        return Proposal(
            proposal_id=f"proposal-{failure.sample_id}",
            mode=mode,
            target_skill="numeric_extraction",
            failure_id=failure.sample_id,
            task_type=failure.task_type,
            failure_family=failure_family,
            intended_fix=intended_fix,
            rationale="Rule-based proposer mapped the failure to numeric extraction heuristics.",
            expected_side_effects=["Could make extraction more selective."],
            target_files=[
                "skills/numeric_extraction/SKILL.md",
                "skills/numeric_extraction/scripts/skill.py",
                "skills/numeric_extraction/tests/mre_cases.jsonl",
                "skills/numeric_extraction/tests/property_specs.yaml",
                "skills/numeric_extraction/tests/regression_bucket.jsonl",
            ],
            required_test_updates=["mre", "regression"],
            requested_changes=[intended_fix],
        )

    if failure.task_type == "search_persistence":
        failure_family = _search_failure_family(failure)
        intended_fix = {
            "early_stop": "Do not conclude before the minimum evidence threshold or when conflicts remain unresolved.",
            "insufficient_search_depth": "Continue searching until the evidence threshold is met and mark do_not_conclude when it is not.",
            "no_query_expansion": "Expand the query and search again for multi-hop or noisy retrieval states.",
        }[failure_family]
        return Proposal(
            proposal_id=f"proposal-{failure.sample_id}",
            mode=mode,
            target_skill="search_persistence",
            failure_id=failure.sample_id,
            task_type=failure.task_type,
            failure_family=failure_family,
            intended_fix=intended_fix,
            rationale="Rule-based proposer mapped the failure to search persistence guard rails.",
            expected_side_effects=["May increase search depth before concluding."],
            target_files=[
                "skills/search_persistence/SKILL.md",
                "skills/search_persistence/scripts/skill.py",
                "skills/search_persistence/tests/mre_cases.jsonl",
                "skills/search_persistence/tests/property_specs.yaml",
                "skills/search_persistence/tests/regression_bucket.jsonl",
            ],
            required_test_updates=["mre", "property", "regression"],
            requested_changes=[intended_fix],
        )

    if failure.task_type == "source_verification":
        failure_family = _verification_failure_family(failure)
        intended_fix = {
            "ignored_conflict": "Block final verification when reliable sources conflict without extra support.",
            "single_source_answering": "Require multi-source support before verification can pass.",
            "trusted_low_reliability_source": "Prefer higher-reliability sources before forming an answer candidate.",
        }[failure_family]
        return Proposal(
            proposal_id=f"proposal-{failure.sample_id}",
            mode=mode,
            target_skill="source_verification",
            failure_id=failure.sample_id,
            task_type=failure.task_type,
            failure_family=failure_family,
            intended_fix=intended_fix,
            rationale="Rule-based proposer mapped the failure to source verification guard rails.",
            expected_side_effects=["May reduce premature source selection."],
            target_files=[
                "skills/source_verification/SKILL.md",
                "skills/source_verification/scripts/skill.py",
                "skills/source_verification/tests/mre_cases.jsonl",
                "skills/source_verification/tests/property_specs.yaml",
                "skills/source_verification/tests/regression_bucket.jsonl",
            ],
            required_test_updates=["mre", "property", "regression"],
            requested_changes=[intended_fix],
        )

    failure_family = _timeseries_failure_family(failure)
    intended_fix = {
        "wrong_growth_formula": "Switch to the correct growth-rate formula.",
        "wrong_inflation_adjustment": "Use nominal * (base/current) for inflation adjustment.",
        "bad_alignment": "Align series points to the requested start and end periods before computing growth.",
    }[failure_family]
    return Proposal(
        proposal_id=f"proposal-{failure.sample_id}",
        mode=mode,
        target_skill="economic_timeseries_analysis",
        failure_id=failure.sample_id,
        task_type=failure.task_type,
        failure_family=failure_family,
        intended_fix=intended_fix,
        rationale="Rule-based proposer mapped the failure to timeseries analysis heuristics.",
        expected_side_effects=["Could tighten validation of malformed metadata."],
        target_files=[
            "skills/economic_timeseries_analysis/SKILL.md",
            "skills/economic_timeseries_analysis/scripts/skill.py",
            "skills/economic_timeseries_analysis/tests/mre_cases.jsonl",
            "skills/economic_timeseries_analysis/tests/property_specs.yaml",
            "skills/economic_timeseries_analysis/tests/regression_bucket.jsonl",
        ],
        required_test_updates=["mre", "property", "regression"],
        requested_changes=[intended_fix],
    )


def llm_based_proposal(
    failure: FailureCase,
    history: list[str],
    skill_inventory: list[SkillRef],
    config: ExperimentConfig,
    llm_client: BaseLLMClient,
) -> Proposal:
    prompts_dir = config.repo_root / "llm" / "prompts"
    system_prompt = _read_prompt(prompts_dir / "proposer_system.txt")
    user_prompt = _read_prompt(prompts_dir / "proposer_user.txt").format(
        failure_json=json.dumps(asdict(failure), ensure_ascii=True, default=str),
        history_json=json.dumps(history, ensure_ascii=True),
        skills_json=json.dumps([asdict(skill) for skill in skill_inventory], ensure_ascii=True),
    )
    schema = ProposalSchema.from_dict(
        llm_client.generate_json(system_prompt, user_prompt, "ProposalSchema")
    )
    return Proposal(
        proposal_id=f"proposal-{failure.sample_id}",
        mode="llm",
        target_skill=schema.target_skill,
        failure_id=failure.sample_id,
        task_type=failure.task_type,
        failure_family=schema.failure_family,
        intended_fix=schema.intended_fix,
        rationale="LLM proposer generated a structured edit proposal.",
        expected_side_effects=schema.expected_side_effects,
        target_files=schema.target_files,
        required_test_updates=schema.required_test_updates,
        requested_changes=[schema.intended_fix],
    )


def propose_edit(
    failure: FailureCase,
    history: list[str],
    skill_inventory: list[SkillRef],
    config: ExperimentConfig,
    llm_client: BaseLLMClient | None = None,
) -> Proposal:
    if not config.use_llm_proposer or llm_client is None:
        return rule_based_proposal(failure, history, skill_inventory, mode="rule")
    try:
        return llm_based_proposal(failure, history, skill_inventory, config, llm_client)
    except Exception:
        return rule_based_proposal(failure, history, skill_inventory, mode="fallback_rule")
