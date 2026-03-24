from __future__ import annotations

import json
import unittest

from experiments.run_suite import run_suite
from tests.support import make_repo_copy, make_test_config


class SealQASuiteSmokeTests(unittest.TestCase):
    def test_run_suite_generates_sealqa_aggregate_summary(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(
            repo_root,
            benchmark_name="sealqa_mini",
            experiment_name="suite_smoke",
            output_dir="outputs/sealqa_mini/suite_smoke",
            max_iterations=3,
            num_runs=2,
        )

        aggregate = run_suite(config)

        run_root = repo_root / "outputs" / "sealqa_mini" / "suite_smoke" / "runs"
        self.assertTrue((run_root / "run_001" / "summary.json").exists())
        self.assertTrue((run_root / "run_002" / "summary.json").exists())
        aggregate_path = repo_root / "outputs" / "sealqa_mini" / "suite_smoke" / "aggregated" / "aggregate_summary.json"
        self.assertTrue(aggregate_path.exists())
        payload = json.loads(aggregate_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["num_runs"], 2)
        self.assertEqual(payload["benchmark_name"], "sealqa_mini")
        self.assertEqual(aggregate["num_runs"], 2)
