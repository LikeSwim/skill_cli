from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ProposalSchema:
    mode: str
    target_skill: str
    failure_family: str
    intended_fix: str
    expected_side_effects: list[str] = field(default_factory=list)
    required_test_updates: list[str] = field(default_factory=list)
    target_files: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ProposalSchema:
        return cls(
            mode=str(payload["mode"]),
            target_skill=str(payload["target_skill"]),
            failure_family=str(payload["failure_family"]),
            intended_fix=str(payload["intended_fix"]),
            expected_side_effects=[str(item) for item in payload.get("expected_side_effects", [])],
            required_test_updates=[str(item) for item in payload.get("required_test_updates", [])],
            target_files=[str(item) for item in payload.get("target_files", [])],
        )


@dataclass(slots=True)
class BuilderPatchPlanSchema:
    mode: str
    skill_md_append: list[str] = field(default_factory=list)
    script_patch_notes: list[str] = field(default_factory=list)
    new_mre_cases: list[dict[str, Any]] = field(default_factory=list)
    new_property_specs: list[dict[str, Any]] = field(default_factory=list)
    new_regression_cases: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> BuilderPatchPlanSchema:
        return cls(
            mode=str(payload["mode"]),
            skill_md_append=list(payload.get("skill_md_append", [])),
            script_patch_notes=list(payload.get("script_patch_notes", [])),
            new_mre_cases=list(payload.get("new_mre_cases", [])),
            new_property_specs=list(payload.get("new_property_specs", [])),
            new_regression_cases=list(payload.get("new_regression_cases", [])),
        )
