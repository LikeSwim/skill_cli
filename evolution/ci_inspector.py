from __future__ import annotations

import warnings
from pathlib import Path

from app.config import ExperimentConfig, default_repo_root
from ci.mre_runner import run_mre_suite
from ci.property_runner import run_property_suite
from ci.regression_runner import run_regression_suite
from ci.report import build_skill_ci_report, load_structured_file
from core.types import SkillCIReport


def _empty_result(name: str) -> dict[str, object]:
    return {
        "name": name,
        "total": 0,
        "passed": 0,
        "pass_rate": 1.0,
        "failed_ids": [],
        "failed_names": [],
        "results": [],
        "skipped": True,
    }


def run_skill_local_ci(
    skill_name: str,
    config: ExperimentConfig,
    repo_root: Path | None = None,
) -> SkillCIReport:
    repo_root = (repo_root or default_repo_root()).resolve()
    ci_path = repo_root / "skills" / skill_name / "ci.yaml"
    thresholds = load_structured_file(ci_path).get(
        "thresholds",
        {"mre_pass_rate": 1.0, "property_pass_rate": 1.0, "regression_pass_rate": 1.0},
    )

    enabled_checks: list[str] = []
    skipped_checks: list[str] = []

    if config.enable_mre:
        enabled_checks.append("mre")
        mre_result = run_mre_suite(skill_name, repo_root=repo_root)
    else:
        skipped_checks.append("mre")
        mre_result = _empty_result("mre")

    if config.enable_property:
        enabled_checks.append("property")
        property_result = run_property_suite(skill_name, repo_root=repo_root)
    else:
        skipped_checks.append("property")
        property_result = _empty_result("property")

    if config.enable_regression:
        enabled_checks.append("regression")
        regression_result = run_regression_suite(skill_name, repo_root=repo_root)
    else:
        skipped_checks.append("regression")
        regression_result = _empty_result("regression")

    if not enabled_checks:
        warnings.warn("all local CI checks are disabled; accepting by default", stacklevel=2)
        accepted = True
    else:
        accepted = True
        if "mre" in enabled_checks:
            accepted &= mre_result["pass_rate"] >= thresholds.get("mre_pass_rate", 1.0)
        if "property" in enabled_checks:
            accepted &= property_result["pass_rate"] >= thresholds.get("property_pass_rate", 1.0)
        if "regression" in enabled_checks:
            accepted &= regression_result["pass_rate"] >= thresholds.get("regression_pass_rate", 1.0)

    return build_skill_ci_report(
        skill_name=skill_name,
        thresholds=thresholds,
        mre_result=mre_result,
        property_result=property_result,
        regression_result=regression_result,
        enabled_checks=enabled_checks,
        skipped_checks=skipped_checks,
        accepted=accepted,
    )
