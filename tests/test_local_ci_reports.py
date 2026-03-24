from __future__ import annotations

import unittest

from evolution.ci_inspector import run_skill_local_ci
from tests.support import make_repo_copy, make_test_config


class LocalCIReportTests(unittest.TestCase):
    def test_ci_inspector_returns_complete_skill_report(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(repo_root)

        report = run_skill_local_ci("economic_timeseries_analysis", config, repo_root=repo_root)

        self.assertTrue(report.accepted)
        self.assertEqual(report.failed_mre_ids, [])
        self.assertEqual(report.failed_property_names, [])
        self.assertEqual(report.failed_regression_ids, [])
        self.assertEqual(report.enabled_checks, ["mre", "property", "regression"])
        self.assertEqual(report.skipped_checks, [])
        self.assertIn("mre", report.details)
        self.assertIn("property", report.details)
        self.assertIn("regression", report.details)
