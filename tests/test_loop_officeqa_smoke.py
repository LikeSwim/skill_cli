from __future__ import annotations

import json
import unittest

from evolution.loop import run_evolution_loop
from tests.support import make_repo_copy, make_test_config


class OfficeQALoopSmokeTests(unittest.TestCase):
    def test_loop_writes_iteration_logs_and_summary(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(repo_root, max_iterations=2)

        _, records, summary = run_evolution_loop(config, run_id="run_dev")

        self.assertEqual(len(records), 2)
        self.assertEqual(summary["num_accepted"], 2)
        run_root = repo_root / "outputs" / "officeqa_mini" / "full" / "runs" / "run_dev"
        self.assertTrue((run_root / "iterations" / "iteration_001" / "iteration.json").exists())
        self.assertTrue((run_root / "iterations" / "iteration_002" / "iteration.json").exists())

        summary_path = run_root / "summary.json"
        self.assertTrue(summary_path.exists())
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["total_iterations"], 2)
