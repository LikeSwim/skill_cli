from __future__ import annotations

import unittest
from pathlib import Path

from app.config import load_config


class ConfigLoadingTests(unittest.TestCase):
    def test_load_config_reads_yaml_fields(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        config = load_config(repo_root / "configs" / "officeqa_stronger_global.yaml")

        self.assertEqual(config.experiment_name, "stronger_global")
        self.assertEqual(config.benchmark_name, "officeqa_mini")
        self.assertEqual(config.max_iterations, 5)
        self.assertTrue(config.enable_mre)
        self.assertTrue(config.enable_property)
        self.assertTrue(config.enable_regression)
        self.assertEqual(config.global_validation_mode, "stronger")
        self.assertEqual(config.global_validation_repeats, 3)
        self.assertEqual(config.llm.provider, "mock")
        self.assertEqual(config.output_dir, "outputs/officeqa_mini/stronger_global")
