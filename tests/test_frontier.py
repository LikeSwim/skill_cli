from __future__ import annotations

import unittest

from core.frontier import select_parent, update_frontier, weakest_program
from core.types import ProgramState, SkillRef


def make_program(program_id: str, score: float, iteration: int) -> ProgramState:
    return ProgramState(
        program_id=program_id,
        iteration=iteration,
        benchmark="mockbench",
        skills=[SkillRef(name="numeric_extraction", root_dir="skills/numeric_extraction")],
        score=score,
    )


class FrontierTests(unittest.TestCase):
    def test_select_parent_round_robin_cycles_by_selection_count(self) -> None:
        first = make_program("program-0", 0.5, 0)
        second = make_program("program-1", 0.7, 1)

        self.assertEqual(select_parent([first, second]).program_id, "program-0")
        self.assertEqual(select_parent([first, second]).program_id, "program-1")
        self.assertEqual(select_parent([first, second]).program_id, "program-0")

    def test_update_frontier_keeps_top_scoring_candidates(self) -> None:
        frontier = [make_program("program-0", 0.5, 0), make_program("program-1", 0.7, 1)]
        candidate = make_program("program-2", 0.9, 2)

        updated = update_frontier(frontier, candidate, max_size=2)

        self.assertEqual([program.program_id for program in updated], ["program-2", "program-1"])
        self.assertEqual(weakest_program(updated).program_id, "program-1")
