from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Callable

from core.types import SkillCIReport


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    items: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            items.append(json.loads(stripped))
    return items


def load_structured_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    raw_text = path.read_text(encoding="utf-8").strip()
    if not raw_text:
        return {}
    return json.loads(raw_text)


def load_skill_callable(repo_root: Path, skill_name: str) -> Callable[..., Any]:
    skill_path = repo_root / "skills" / skill_name / "scripts" / "skill.py"
    module_name = f"skill_runtime_{skill_name}_{skill_path.stat().st_mtime_ns}"
    spec = importlib.util.spec_from_file_location(module_name, skill_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load skill module from {skill_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if skill_name == "numeric_extraction":
        return getattr(module, "extract_numeric")
    if skill_name == "economic_timeseries_analysis":
        return getattr(module, "analyze_timeseries")
    if skill_name == "search_persistence":
        return getattr(module, "plan_search_actions")
    if skill_name == "source_verification":
        return getattr(module, "verify_sources")
    raise ValueError(f"unknown skill: {skill_name}")


def matches_expected(prediction: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        return all(prediction.get(key) == value for key, value in expected.items())
    if isinstance(expected, list):
        if not isinstance(prediction, list):
            return False
        return all(item in prediction for item in expected)
    return prediction == expected


def compute_rate(passed: int, total: int) -> float:
    if total == 0:
        return 1.0
    return passed / total


def build_skill_ci_report(
    skill_name: str,
    thresholds: dict[str, float],
    mre_result: dict[str, Any],
    property_result: dict[str, Any],
    regression_result: dict[str, Any],
    enabled_checks: list[str],
    skipped_checks: list[str],
    accepted: bool,
) -> SkillCIReport:
    return SkillCIReport(
        skill_name=skill_name,
        mre_pass_rate=mre_result["pass_rate"],
        property_pass_rate=property_result["pass_rate"],
        regression_pass_rate=regression_result["pass_rate"],
        failed_mre_ids=list(mre_result.get("failed_ids", [])),
        failed_property_names=list(property_result.get("failed_names", [])),
        failed_regression_ids=list(regression_result.get("failed_ids", [])),
        failed_behavior_checks=list(property_result.get("failed_behavior_checks", [])),
        enabled_checks=enabled_checks,
        skipped_checks=skipped_checks,
        accepted=accepted,
        thresholds=thresholds,
        details={
            "mre": mre_result,
            "property": property_result,
            "regression": regression_result,
        },
    )
