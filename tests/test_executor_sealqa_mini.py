from __future__ import annotations

import unittest

from core.types import ProgramState, SkillRef
from evolution.executor import run_program_on_split
from tests.support import make_repo_copy


class SealQAExecutorTests(unittest.TestCase):
    def test_sealqa_mini_split_runs_search_task_types(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)

        program = ProgramState(
            program_id="program-0",
            iteration=0,
            benchmark="sealqa_mini",
            skills=[
                SkillRef(name="search_persistence", root_dir="skills/search_persistence"),
                SkillRef(name="source_verification", root_dir="skills/source_verification"),
            ],
        )
        results = run_program_on_split(
            program,
            repo_root / "benchmarks" / "sealqa_mini" / "train.jsonl",
            repo_root=repo_root,
        )

        self.assertEqual(len(results), 16)
        self.assertEqual({result["task_type"] for result in results}, {"search_persistence", "source_verification"})
        self.assertTrue(any(result["suspected_skill"] == "search_persistence" for result in results))
        self.assertTrue(any(result["suspected_skill"] == "source_verification" for result in results))
        self.assertTrue(all("selected_skill=" in result["trace"][0] for result in results))
