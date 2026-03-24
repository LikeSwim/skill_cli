from __future__ import annotations

from core.types import ProgramState


def select_parent(frontier: list[ProgramState], strategy: str = "round_robin") -> ProgramState:
    if not frontier:
        raise ValueError("frontier is empty")
    if strategy != "round_robin":
        raise ValueError(f"unsupported selection strategy: {strategy}")

    parent = min(frontier, key=lambda item: (item.selection_count, item.iteration, item.program_id))
    parent.selection_count += 1
    return parent


def weakest_program(frontier: list[ProgramState]) -> ProgramState:
    if not frontier:
        raise ValueError("frontier is empty")
    return min(frontier, key=lambda item: (item.score, -item.iteration, item.program_id))


def update_frontier(
    frontier: list[ProgramState], candidate: ProgramState, max_size: int
) -> list[ProgramState]:
    if max_size <= 0:
        raise ValueError("max_size must be positive")

    next_frontier = list(frontier)
    next_frontier.append(candidate)
    next_frontier.sort(key=lambda item: (item.score, -item.iteration, item.program_id), reverse=True)
    return next_frontier[:max_size]
