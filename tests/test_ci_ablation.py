from __future__ import annotations

import unittest
import warnings

from evolution.ci_inspector import run_skill_local_ci
from tests.support import make_repo_copy, make_test_config


class CIAblationTests(unittest.TestCase):
    def test_ci_inspector_honors_enabled_and_skipped_checks(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(
            repo_root,
            experiment_name="no_mre",
            enable_mre=False,
            enable_property=True,
            enable_regression=False,
        )

        report = run_skill_local_ci("economic_timeseries_analysis", config, repo_root=repo_root)

        self.assertTrue(report.accepted)
        self.assertEqual(report.enabled_checks, ["property"])
        self.assertEqual(report.skipped_checks, ["mre", "regression"])

    def test_ci_inspector_warns_when_all_checks_are_disabled(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)
        config = make_test_config(
            repo_root,
            experiment_name="ci_off",
            enable_mre=False,
            enable_property=False,
            enable_regression=False,
        )

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            report = run_skill_local_ci("numeric_extraction", config, repo_root=repo_root)

        self.assertTrue(report.accepted)
        self.assertEqual(report.enabled_checks, [])
        self.assertEqual(report.skipped_checks, ["mre", "property", "regression"])
        self.assertTrue(any("all local CI checks are disabled" in str(item.message) for item in caught))
