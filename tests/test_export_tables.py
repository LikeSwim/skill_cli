from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from experiments.export_tables import export_main_table


class ExportTablesTests(unittest.TestCase):
    def test_export_main_table_writes_markdown_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_root = Path(temp_dir) / "aggregated"
            export_main_table(
                {
                    "Full": {
                        "mean_final_best_score": 1.0,
                        "mean_acceptance_precision": 0.9,
                        "mean_worst_step_drop": -0.1,
                        "mean_avg_regression_rate": 0.05,
                    },
                    "w/o MRE": {
                        "mean_final_best_score": 0.8,
                        "mean_acceptance_precision": 0.7,
                        "mean_worst_step_drop": -0.2,
                        "mean_avg_regression_rate": 0.1,
                    },
                },
                output_root,
            )

            md_path = output_root / "main_table.md"
            csv_path = output_root / "main_table.csv"
            self.assertTrue(md_path.exists())
            self.assertTrue(csv_path.exists())
            self.assertIn("| Full | 1.0000 | 0.9000 | -0.1000 | 0.0500 |", md_path.read_text(encoding="utf-8"))

            with csv_path.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[0], ["Method", "Final Score", "Acceptance Precision", "Worst-Step Drop", "Avg Regression Rate"])
            self.assertEqual(rows[1][0], "Full")
