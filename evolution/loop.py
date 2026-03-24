from __future__ import annotations

import csv
import json
import random
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.config import ExperimentConfig
from core.frontier import select_parent, update_frontier
from core.state import EvolutionState, bootstrap_state, clone_program
from core.types import AdmissionDecision, GlobalEvalReport, IterationRecord
from evolution.admission import decide_admission, run_global_validation
from evolution.builder import build_patch, revert_patch
from evolution.ci_inspector import run_skill_local_ci
from evolution.executor import collect_failures, run_program_on_split
from evolution.proposer import propose_edit
from llm.client import build_llm_client


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")


def _write_scores_csv(path: Path, rows: list[dict[str, float | int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["iteration", "score"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _prepare_run_workspace(config: ExperimentConfig, run_root: Path) -> ExperimentConfig:
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace_root = run_root / "workspace"
    workspace_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(config.repo_root / "skills", workspace_root / "skills")
    shutil.copytree(config.repo_root / "benchmarks", workspace_root / "benchmarks")
    return config.with_workspace(workspace_root)


def _empty_global_report(parent_score: float) -> GlobalEvalReport:
    return GlobalEvalReport(
        split_name="val",
        score=parent_score,
        num_examples=0,
        num_correct=0,
        repeated_scores=None,
        details={"skipped": True},
    )


def _enabled_checks_from_config(config: ExperimentConfig) -> tuple[list[str], list[str]]:
    enabled: list[str] = []
    skipped: list[str] = []
    for name, enabled_flag in (
        ("mre", config.enable_mre),
        ("property", config.enable_property),
        ("regression", config.enable_regression),
    ):
        (enabled if enabled_flag else skipped).append(name)
    return enabled, skipped


def _save_iteration_files(
    iteration_root: Path,
    record: IterationRecord,
    proposal_payload: dict[str, Any] | None,
    local_ci_payload: dict[str, Any] | None,
    global_payload: dict[str, Any] | None,
    decision_payload: dict[str, Any],
    extra_payload: dict[str, Any],
) -> None:
    _write_json(iteration_root / "iteration.json", {**asdict(record), **extra_payload})
    _write_json(iteration_root / "proposal.json", proposal_payload)
    _write_json(iteration_root / "local_ci_report.json", local_ci_payload)
    _write_json(iteration_root / "global_eval_report.json", global_payload)
    _write_json(iteration_root / "decision.json", decision_payload)


def _build_summary(
    config: ExperimentConfig,
    run_id: str,
    state: EvolutionState,
    records: list[IterationRecord],
    scores_by_iteration: list[dict[str, float | int]],
) -> dict[str, Any]:
    accepted_records = [record for record in records if record.accepted]
    rejected_records = [record for record in records if record.proposal is not None and not record.accepted]
    score_values = [float(item["score"]) for item in scores_by_iteration]
    deltas = [score_values[index] - score_values[index - 1] for index in range(1, len(score_values))]
    local_ci_failures_by_type: Counter[str] = Counter()
    reject_reasons_count: Counter[str] = Counter()
    checks_usage_count: Counter[str] = Counter()
    proposer_fallback_count = 0
    builder_fallback_count = 0
    regression_rates: list[float] = []

    for record in records:
        if record.proposer_mode == "fallback_rule":
            proposer_fallback_count += 1
        if record.builder_mode == "fallback_rule":
            builder_fallback_count += 1
        if record.reject_reason:
            reject_reasons_count[record.reject_reason] += 1
        for check_name in record.enabled_checks:
            checks_usage_count[check_name] += 1
        if record.local_ci_report is None:
            continue
        if record.local_ci_report.failed_mre_ids:
            local_ci_failures_by_type["mre"] += 1
        if record.local_ci_report.failed_property_names:
            local_ci_failures_by_type["property"] += 1
        if record.local_ci_report.failed_regression_ids:
            local_ci_failures_by_type["regression"] += 1
        if "regression" in record.local_ci_report.enabled_checks:
            regression_rates.append(1.0 - record.local_ci_report.regression_pass_rate)

    return {
        "experiment_name": config.experiment_name,
        "benchmark_name": config.benchmark_name,
        "run_id": run_id,
        "total_iterations": len(records),
        "num_accepted": len(accepted_records),
        "num_rejected": len(rejected_records),
        "acceptance_precision": len(accepted_records) / max(1, len(accepted_records) + len(rejected_records)),
        "final_best_score": state.frontier[0].score if state.frontier else 0.0,
        "worst_step_drop": min(deltas) if deltas else 0.0,
        "scores_by_iteration": scores_by_iteration,
        "avg_regression_rate": sum(regression_rates) / len(regression_rates) if regression_rates else 0.0,
        "proposer_fallback_count": proposer_fallback_count,
        "builder_fallback_count": builder_fallback_count,
        "local_ci_failures_by_type": dict(local_ci_failures_by_type),
        "reject_reasons_count": dict(reject_reasons_count),
        "checks_usage_count": dict(checks_usage_count),
    }


def run_evolution_loop(
    config: ExperimentConfig,
    run_id: str,
) -> tuple[EvolutionState, list[IterationRecord], dict[str, Any]]:
    random.seed(config.random_seed)
    run_root = config.run_root(run_id)
    run_config = _prepare_run_workspace(config, run_root)
    llm_client = build_llm_client(run_config)
    state = bootstrap_state(run_config)
    records: list[IterationRecord] = []
    baseline_score = state.frontier[0].score if state.frontier else 0.0
    scores_by_iteration: list[dict[str, float | int]] = [{"iteration": 0, "score": baseline_score}]

    for step_index in range(1, run_config.max_iterations + 1):
        parent = select_parent(state.frontier)
        train_results = run_program_on_split(parent, run_config.train_split_path, repo_root=run_config.active_root)
        failures = collect_failures(train_results, threshold=run_config.failure_threshold)
        enabled_checks, skipped_checks = _enabled_checks_from_config(run_config)
        iteration_root = run_root / "iterations" / f"iteration_{step_index:03d}"

        if not failures:
            record = IterationRecord(
                iteration=step_index,
                parent_program_id=parent.program_id,
                proposal=None,
                target_skill=None,
                local_ci_report=None,
                global_eval_report=None,
                proposer_mode="none",
                builder_mode="none",
                enabled_checks=enabled_checks,
                skipped_checks=skipped_checks,
                baseline_score_before_patch=parent.score,
                candidate_score_after_patch=None,
                accepted=False,
                reject_reason="no_failure",
            )
            records.append(record)
            scores_by_iteration.append({"iteration": step_index, "score": state.frontier[0].score})
            _save_iteration_files(
                iteration_root,
                record,
                proposal_payload=None,
                local_ci_payload=None,
                global_payload=None,
                decision_payload={"accepted": False, "reason": "no_failure"},
                extra_payload={"failure": None},
            )
            state.iteration = step_index
            state.history.append(f"iteration {step_index}: no failures")
            break

        failure = failures[0]
        proposal = propose_edit(failure, state.history, parent.skills, run_config, llm_client=llm_client)
        patch_artifact = build_patch(
            proposal,
            failure,
            repo_root=run_config.active_root,
            config=run_config,
            llm_client=llm_client,
        )
        local_ci = run_skill_local_ci(proposal.target_skill, run_config, repo_root=run_config.active_root)
        candidate = clone_program(
            parent,
            new_program_id=f"program-{state.next_program_index}",
            iteration=step_index,
            updated_skill=proposal.target_skill,
        )

        if local_ci.accepted:
            global_report = run_global_validation(
                candidate,
                run_config.val_split_path,
                run_config,
                repo_root=run_config.active_root,
            )
        else:
            global_report = _empty_global_report(parent.score)

        decision = decide_admission(local_ci, global_report, parent.score, run_config)
        if decision.accepted:
            candidate.score = global_report.score
            candidate.accepted = True
            candidate.notes.append(proposal.proposal_id)
            state.frontier = update_frontier(state.frontier, candidate, run_config.frontier_size)
            state.history.append(
                f"iteration {step_index}: accepted {proposal.proposal_id} delta={decision.global_delta:.2f}"
            )
        else:
            revert_patch(patch_artifact)
            state.history.append(
                f"iteration {step_index}: rejected {proposal.proposal_id} because {decision.reason}"
            )

        record = IterationRecord(
            iteration=step_index,
            parent_program_id=parent.program_id,
            proposal=proposal,
            target_skill=proposal.target_skill,
            local_ci_report=local_ci,
            global_eval_report=global_report,
            proposer_mode=proposal.mode,
            builder_mode=patch_artifact.mode,
            enabled_checks=local_ci.enabled_checks,
            skipped_checks=local_ci.skipped_checks,
            baseline_score_before_patch=parent.score,
            candidate_score_after_patch=global_report.score,
            accepted=decision.accepted,
            reject_reason=None if decision.accepted else decision.reason,
        )
        records.append(record)
        scores_by_iteration.append({"iteration": step_index, "score": state.frontier[0].score})
        _save_iteration_files(
            iteration_root,
            record,
            proposal_payload=asdict(proposal),
            local_ci_payload=asdict(local_ci),
            global_payload=asdict(global_report),
            decision_payload=asdict(decision),
            extra_payload={"failure": asdict(failure), "patch_summary": patch_artifact.summary},
        )
        state.iteration = step_index
        state.next_program_index += 1

    summary = _build_summary(run_config, run_id, state, records, scores_by_iteration)
    _write_json(run_root / "summary.json", summary)
    _write_scores_csv(run_root / "scores.csv", scores_by_iteration)
    return state, records, summary
