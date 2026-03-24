from __future__ import annotations

from pathlib import Path

from app.config import ExperimentConfig, default_repo_root
from core.types import AdmissionDecision, GlobalEvalReport, ProgramState, SkillCIReport
from evolution.executor import average_score, run_program_on_split


def run_global_validation(
    program: ProgramState,
    val_split: Path,
    config: ExperimentConfig,
    repo_root: Path | None = None,
) -> GlobalEvalReport:
    repo_root = (repo_root or default_repo_root()).resolve()
    repeats = 1 if config.global_validation_mode == "standard" else max(1, config.global_validation_repeats)
    repeated_scores: list[float] = []
    num_examples = 0
    num_correct = 0
    for _ in range(repeats):
        results = run_program_on_split(program, val_split, repo_root=repo_root)
        repeated_scores.append(average_score(results))
        num_examples = len(results)
        num_correct = sum(int(result["score"] >= config.failure_threshold) for result in results)

    score = sum(repeated_scores) / len(repeated_scores) if repeated_scores else 0.0
    return GlobalEvalReport(
        split_name=val_split.stem,
        score=score,
        num_examples=num_examples,
        num_correct=num_correct,
        repeated_scores=repeated_scores if repeats > 1 else None,
        details={"mode": config.global_validation_mode},
    )


def decide_admission(
    skill_ci_report: SkillCIReport,
    global_eval_report: GlobalEvalReport,
    baseline_score: float,
    config: ExperimentConfig,
) -> AdmissionDecision:
    delta = global_eval_report.score - baseline_score
    if not skill_ci_report.accepted:
        return AdmissionDecision(
            accepted=False,
            reason="local_ci_failed",
            local_ci_ok=False,
            global_delta=delta,
            required_delta=config.global_min_delta,
            score=global_eval_report.score,
            baseline_score=baseline_score,
        )
    if delta < 0:
        return AdmissionDecision(
            accepted=False,
            reason="global_delta_negative",
            local_ci_ok=True,
            global_delta=delta,
            required_delta=config.global_min_delta,
            score=global_eval_report.score,
            baseline_score=baseline_score,
        )
    if delta < config.global_min_delta:
        return AdmissionDecision(
            accepted=False,
            reason="global_delta_below_threshold",
            local_ci_ok=True,
            global_delta=delta,
            required_delta=config.global_min_delta,
            score=global_eval_report.score,
            baseline_score=baseline_score,
        )
    return AdmissionDecision(
        accepted=True,
        reason="passed",
        local_ci_ok=True,
        global_delta=delta,
        required_delta=config.global_min_delta,
        score=global_eval_report.score,
        baseline_score=baseline_score,
    )
