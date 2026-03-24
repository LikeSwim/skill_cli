from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from experiments.export_tables import export_combined_main_table, export_grouped_main_tables


class CombinedExportTableTests(unittest.TestCase):
    def test_combined_export_writes_per_benchmark_and_combined_tables(self) -> None:
        entries = [
            (
                "officeqa_mini",
                "Full",
                {
                    "mean_final_best_score": 1.0,
                    "mean_acceptance_precision": 0.9,
                    "mean_worst_step_drop": -0.05,
                    "mean_avg_regression_rate": 0.02,
                },
            ),
            (
                "sealqa_mini",
                "Full",
                {
                    "mean_final_best_score": 0.95,
                    "mean_acceptance_precision": 0.85,
                    "mean_worst_step_drop": -0.08,
                    "mean_avg_regression_rate": 0.03,
                },
            ),
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            outputs_root = Path(temp_dir) / "outputs"
            export_grouped_main_tables(entries, outputs_root)
            export_combined_main_table(entries, outputs_root / "combined")

            office_table = outputs_root / "officeqa_mini" / "aggregated" / "main_table.md"
            seal_table = outputs_root / "sealqa_mini" / "aggregated" / "main_table.md"
            combined_table = outputs_root / "combined" / "combined_main_table.md"

            self.assertTrue(office_table.exists())
            self.assertTrue(seal_table.exists())
            self.assertTrue(combined_table.exists())
            content = combined_table.read_text(encoding="utf-8")
            self.assertIn("| officeqa_mini | Full | 1.0000 | 0.9000 | -0.0500 | 0.0200 |", content)
            self.assertIn("| sealqa_mini | Full | 0.9500 | 0.8500 | -0.0800 | 0.0300 |", content)
