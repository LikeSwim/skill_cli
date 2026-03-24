from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import default_repo_root
from ci.mre_runner import _invoke_skill
from ci.report import compute_rate, load_jsonl, load_skill_callable, matches_expected


def load_regression_bucket(path: Path) -> list[dict[str, Any]]:
    return load_jsonl(path)


def run_regression_suite(skill_name: str, repo_root: Path | None = None) -> dict[str, Any]:
    repo_root = (repo_root or default_repo_root()).resolve()
    cases_path = repo_root / "skills" / skill_name / "tests" / "regression_bucket.jsonl"
    skill_callable = load_skill_callable(repo_root, skill_name)
    cases = load_regression_bucket(cases_path)

    passed = 0
    regressions = 0
    failed_ids: list[str] = []
    results: list[dict[str, Any]] = []
    for case in cases:
        prediction = _invoke_skill(skill_name, skill_callable, case["input"])
        ok = matches_expected(prediction, case["expected"])
        passed += int(ok)
        regressions += int(not ok)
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
        "regressions": regressions,
        "failed_ids": failed_ids,
        "results": results,
    }
