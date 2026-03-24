from __future__ import annotations

import unittest

from core.types import ProgramState, SkillRef
from evolution.executor import run_program_on_split
from tests.support import make_repo_copy


class OfficeQAExecutorTests(unittest.TestCase):
    def test_officeqa_mini_split_runs_both_task_types(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)

        program = ProgramState(
            program_id="program-0",
            iteration=0,
            benchmark="officeqa_mini",
            skills=[
                SkillRef(name="numeric_extraction", root_dir="skills/numeric_extraction"),
                SkillRef(
                    name="economic_timeseries_analysis",
                    root_dir="skills/economic_timeseries_analysis",
                ),
            ],
        )
        results = run_program_on_split(
            program,
            repo_root / "benchmarks" / "officeqa_mini" / "train.jsonl",
            repo_root=repo_root,
        )

        self.assertEqual(len(results), 16)
        self.assertEqual({result["task_type"] for result in results}, {"numeric_extraction", "timeseries_analysis"})
        self.assertTrue(any(result["suspected_skill"] == "numeric_extraction" for result in results))
        self.assertTrue(any(result["suspected_skill"] == "economic_timeseries_analysis" for result in results))
