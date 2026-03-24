from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class SkillRef:
    name: str
    root_dir: str
    version: int = 0
    description: str = ""


@dataclass(slots=True)
class ProgramState:
    program_id: str
    iteration: int
    benchmark: str
    skills: list[SkillRef]
    score: float = 0.0
    parent_id: str | None = None
    train_score: float = 0.0
    last_updated_skill: str | None = None
    accepted: bool = True
    selection_count: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class FailureCase:
    sample_id: str
    question: str
    context: str
    ground_truth: Any
    prediction: Any
    task_type: str
    metadata: dict[str, Any]
    retrievals: list[dict[str, Any]] | None
    score: float
    failure_type: str
    suspected_skill: str
    trace: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Proposal:
    proposal_id: str
    mode: str
    target_skill: str
    failure_id: str
    task_type: str
    failure_family: str
    intended_fix: str
    rationale: str
    expected_side_effects: list[str] = field(default_factory=list)
    target_files: list[str] = field(default_factory=list)
    required_test_updates: list[str] = field(default_factory=list)
    requested_changes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PatchArtifact:
    proposal_id: str
    mode: str
    skill_name: str
    changed_files: list[str]
    summary: str
    backup_contents: dict[str, str] = field(default_factory=dict, repr=False)


@dataclass(slots=True)
class SkillCIReport:
    skill_name: str
    mre_pass_rate: float
    property_pass_rate: float
    regression_pass_rate: float
    failed_mre_ids: list[str]
    failed_property_names: list[str]
    failed_regression_ids: list[str]
    failed_behavior_checks: list[str]
    enabled_checks: list[str]
    skipped_checks: list[str]
    accepted: bool
    thresholds: dict[str, float] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GlobalEvalReport:
    split_name: str
    score: float
    num_examples: int
    num_correct: int
    repeated_scores: list[float] | None = None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AdmissionDecision:
    accepted: bool
    reason: str
    local_ci_ok: bool
    global_delta: float
    required_delta: float
    score: float
    baseline_score: float


@dataclass(slots=True)
class IterationRecord:
    iteration: int
    parent_program_id: str
    proposal: Proposal | None
    target_skill: str | None
    local_ci_report: SkillCIReport | None
    global_eval_report: GlobalEvalReport | None
    proposer_mode: str
    builder_mode: str
    enabled_checks: list[str]
    skipped_checks: list[str]
    baseline_score_before_patch: float
    candidate_score_after_patch: float | None
    accepted: bool
    reject_reason: str | None
