from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from app.config import ExperimentConfig
from core.types import ProgramState, SkillRef
from evolution.executor import average_score, run_program_on_split


@dataclass(slots=True)
class EvolutionState:
    benchmark: str
    frontier: list[ProgramState]
    history: list[str] = field(default_factory=list)
    iteration: int = 0
    next_program_index: int = 1


def load_skill_inventory(repo_root: Path) -> list[SkillRef]:
    skills_dir = repo_root / "skills"
    inventory: list[SkillRef] = []
    for skill_dir in sorted(path for path in skills_dir.iterdir() if path.is_dir()):
        inventory.append(
            SkillRef(
                name=skill_dir.name,
                root_dir=str(skill_dir.relative_to(repo_root)),
                description=f"Skill located at {skill_dir.name}",
            )
        )
    return inventory


def clone_program(
    parent: ProgramState,
    new_program_id: str,
    iteration: int,
    updated_skill: str | None = None,
) -> ProgramState:
    next_skills = [
        replace(skill, version=skill.version + 1 if skill.name == updated_skill else skill.version)
        for skill in parent.skills
    ]
    return ProgramState(
        program_id=new_program_id,
        iteration=iteration,
        benchmark=parent.benchmark,
        skills=next_skills,
        score=parent.score,
        parent_id=parent.program_id,
        train_score=parent.train_score,
        last_updated_skill=updated_skill,
        accepted=False,
        notes=list(parent.notes),
    )


def bootstrap_state(config: ExperimentConfig) -> EvolutionState:
    skills = load_skill_inventory(config.active_root)
    root_program = ProgramState(
        program_id="program-0",
        iteration=0,
        benchmark=config.benchmark_name,
        skills=skills,
        accepted=True,
        notes=["bootstrap"],
    )
    baseline_results = run_program_on_split(
        root_program,
        config.val_split_path,
        repo_root=config.active_root,
    )
    baseline_score = average_score(baseline_results)
    root_program.score = baseline_score
    history = [f"bootstrap val score={baseline_score:.2f}"]
    return EvolutionState(benchmark=config.benchmark_name, frontier=[root_program], history=history)
