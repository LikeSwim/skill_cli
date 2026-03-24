from __future__ import annotations

import unittest

from ci.property_runner import run_property_suite
from tests.support import make_repo_copy


class SearchPropertyRunnerTests(unittest.TestCase):
    def test_search_property_runner_handles_search_skill_rules(self) -> None:
        temp_dir, repo_root = make_repo_copy()
        self.addCleanup(temp_dir.cleanup)

        search_report = run_property_suite("search_persistence", repo_root=repo_root)
        verification_report = run_property_suite("source_verification", repo_root=repo_root)

        self.assertEqual(search_report["pass_rate"], 1.0)
        self.assertEqual(search_report["failed_behavior_checks"], [])
        self.assertEqual(verification_report["pass_rate"], 1.0)
        self.assertEqual(verification_report["failed_behavior_checks"], [])
