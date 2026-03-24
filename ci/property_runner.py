from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from app.config import default_repo_root
from ci.mre_runner import _invoke_skill
from ci.report import compute_rate, load_skill_callable, load_structured_file

SEARCH_BEHAVIOR_RULES = {
    "contains_action",
    "evidence_threshold_check",
    "conflict_requires_no_conclusion",
    "preferred_source_reliability_check",
    "verification_required_check",
}


def _resolve_field(value: Any, path: str) -> Any:
    current = value
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _to_float(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    return float(str(value).replace(",", ""))


def _extract_answer_candidate(text: str) -> str | None:
    match = re.search(r"answer\s*:\s*([^.;,\n]+)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None


def _select_series_values(metadata: dict[str, Any]) -> tuple[float, float]:
    series = metadata.get("series", [])
    if not series:
        raise ValueError("series is required")

    start_period = metadata.get("start_period")
    end_period = metadata.get("end_period")
    if start_period and end_period:
        by_period = {point["period"]: point["value"] for point in series}
        return float(by_period[start_period]), float(by_period[end_period])

    first = series[0]["value"]
    last = series[-1]["value"]
    return float(first), float(last)


def _selected_sources_are_high_reliability(rule: dict[str, Any], prediction: Any) -> bool:
    retrievals = rule["case"]["retrievals"]
    selected_sources = prediction.get("selected_sources", [])
    if not selected_sources:
        return False
    ranked_sources = [
        item["source"]
        for item in sorted(
            retrievals,
            key=lambda item: float(item.get("reliability", 0.0)),
            reverse=True,
        )
    ]
    top_k = set(ranked_sources[: len(selected_sources)])
    return set(selected_sources).issubset(top_k)


def _verification_has_support(rule: dict[str, Any], prediction: Any) -> bool:
    metadata = rule["case"]["metadata"]
    if not metadata.get("has_conflict"):
        return True
    if not prediction.get("conflict_detected"):
        return False
    if not prediction.get("verification_passed"):
        return True

    selected_sources = prediction.get("selected_sources", [])
    required_sources = int(metadata.get("min_sources_needed", rule.get("min_sources_needed", 2)))
    if len(selected_sources) < required_sources:
        return False

    by_source = {item["source"]: item["text"] for item in rule["case"]["retrievals"]}
    answers = [
        _extract_answer_candidate(by_source[source])
        for source in selected_sources
        if source in by_source
    ]
    answer_counts = Counter(answer.lower() for answer in answers if answer)
    return bool(answer_counts) and max(answer_counts.values()) >= int(rule.get("support_threshold", 2))


def _check_property(rule: dict[str, Any], prediction: Any) -> bool:
    rule_type = rule["type"]
    if rule_type == "field_nonempty":
        value = _resolve_field(prediction, rule["field"])
        return value not in ("", None, [], {})
    if rule_type == "equality":
        value = _resolve_field(prediction, rule["field"])
        return value == rule["value"]
    if rule_type == "approx_numeric":
        value = _resolve_field(prediction, rule["field"])
        tolerance = float(rule.get("tolerance", 1e-3))
        return abs(_to_float(value) - float(rule["value"])) <= tolerance
    if rule_type == "intermediate_contains":
        intermediate = _resolve_field(prediction, "intermediate")
        if not isinstance(intermediate, dict):
            return False
        return all(key in intermediate for key in rule["keys"])
    if rule_type == "contains_action":
        if isinstance(prediction, dict):
            actions = prediction.get("actions", [])
            return isinstance(actions, list) and rule["value"] in actions
        if isinstance(prediction, list):
            return rule["value"] in prediction
        return False
    if rule_type == "evidence_threshold_check":
        min_sources = int(rule.get("min_sources_needed", rule["case"]["metadata"].get("min_sources_needed", 1)))
        evidence_count = int(prediction.get("evidence_count", 0))
        if evidence_count < min_sources:
            return prediction.get("should_conclude") is False
        return True
    if rule_type == "conflict_requires_no_conclusion":
        if rule["case"]["metadata"].get("has_conflict") or prediction.get("conflict_detected"):
            return prediction.get("should_conclude") is False
        return True
    if rule_type == "preferred_source_reliability_check":
        return _selected_sources_are_high_reliability(rule, prediction)
    if rule_type == "verification_required_check":
        return _verification_has_support(rule, prediction)
    if rule_type == "growth_formula_check":
        metadata = rule["case"]["metadata"]
        start_value, end_value = _select_series_values(metadata)
        if start_value == 0:
            return False
        expected = (end_value - start_value) / start_value
        tolerance = float(rule.get("tolerance", 1e-4))
        actual = _to_float(_resolve_field(prediction, rule.get("field", "intermediate.result")))
        return abs(actual - expected) <= tolerance
    if rule_type == "inflation_formula_check":
        metadata = rule["case"]["metadata"]
        expected = float(metadata["nominal"]) * (
            float(metadata["cpi_base"]) / float(metadata["cpi_current"])
        )
        tolerance = float(rule.get("tolerance", 1e-4))
        actual = _to_float(_resolve_field(prediction, rule.get("field", "intermediate.result")))
        return abs(actual - expected) <= tolerance
    raise ValueError(f"unsupported property rule: {rule_type}")


def run_property_suite(skill_name: str, repo_root: Path | None = None) -> dict[str, Any]:
    repo_root = (repo_root or default_repo_root()).resolve()
    specs_path = repo_root / "skills" / skill_name / "tests" / "property_specs.yaml"
    specs = load_structured_file(specs_path).get("properties", [])
    skill_callable = load_skill_callable(repo_root, skill_name)

    passed = 0
    failed_names: list[str] = []
    failed_behavior_checks: list[str] = []
    results: list[dict[str, Any]] = []
    for rule in specs:
        prediction = _invoke_skill(skill_name, skill_callable, rule["case"])
        ok = _check_property(rule, prediction)
        passed += int(ok)
        if not ok:
            failed_names.append(rule["name"])
            if rule["type"] in SEARCH_BEHAVIOR_RULES:
                failed_behavior_checks.append(rule["name"])
        results.append(
            {
                "name": rule["name"],
                "passed": ok,
                "prediction": prediction,
                "type": rule["type"],
            }
        )

    return {
        "total": len(specs),
        "passed": passed,
        "pass_rate": compute_rate(passed, len(specs)),
        "failed_names": failed_names,
        "failed_behavior_checks": failed_behavior_checks,
        "results": results,
    }
