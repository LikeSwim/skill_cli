from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import default_repo_root
from ci.report import compute_rate, load_jsonl, load_skill_callable, matches_expected


def load_mre_cases(path: Path) -> list[dict[str, Any]]:
    return load_jsonl(path)


def _invoke_skill(skill_name: str, skill_callable: Any, case_input: dict[str, Any]) -> Any:
    if skill_name == "numeric_extraction":
        return skill_callable(
            context=case_input["context"],
            field=case_input["field"],
            period=case_input.get("period"),
            expected_unit=case_input.get("expected_unit"),
        )
    if skill_name == "economic_timeseries_analysis":
        return skill_callable(
            question=case_input["question"],
            metadata=case_input["metadata"],
        )
    if skill_name == "search_persistence":
        return skill_callable(
            question=case_input["question"],
            retrievals=case_input["retrievals"],
            metadata=case_input["metadata"],
        )
    if skill_name == "source_verification":
        return skill_callable(
            question=case_input["question"],
            retrievals=case_input["retrievals"],
            metadata=case_input["metadata"],
        )
    raise ValueError(f"unsupported skill for invocation: {skill_name}")


def run_mre_suite(skill_name: str, repo_root: Path | None = None) -> dict[str, Any]:
    repo_root = (repo_root or default_repo_root()).resolve()
    cases_path = repo_root / "skills" / skill_name / "tests" / "mre_cases.jsonl"
    skill_callable = load_skill_callable(repo_root, skill_name)
    cases = load_mre_cases(cases_path)

    passed = 0
    failed_ids: list[str] = []
    results: list[dict[str, Any]] = []
    for case in cases:
        prediction = _invoke_skill(skill_name, skill_callable, case["input"])
        ok = matches_expected(prediction, case["expected"])
        passed += int(ok)
        if not ok:
            failed_ids.append(case["id"])
        results.append(
            {
                "id": case["id"],
                "passed": ok,
                "prediction": prediction,
                "expected": case["expected"],
            }
        )

    return {
        "total": len(cases),
        "passed": passed,
        "pass_rate": compute_rate(passed, len(cases)),
        "failed_ids": failed_ids,
        "results": results,
    }
