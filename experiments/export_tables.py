from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _table_rows(method_to_summary: dict[str, dict[str, Any]]) -> list[list[str]]:
    rows: list[list[str]] = []
    for method, summary in method_to_summary.items():
        rows.append(
            [
                method,
                f"{summary['mean_final_best_score']:.4f}",
                f"{summary['mean_acceptance_precision']:.4f}",
                f"{summary['mean_worst_step_drop']:.4f}",
                f"{summary['mean_avg_regression_rate']:.4f}",
            ]
        )
    return rows


def export_main_table(method_to_summary: dict[str, dict[str, Any]], output_root: Path) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    headers = ["Method", "Final Score", "Acceptance Precision", "Worst-Step Drop", "Avg Regression Rate"]
    rows = _table_rows(method_to_summary)

    md_lines = [
        "| Method | Final Score | Acceptance Precision | Worst-Step Drop | Avg Regression Rate |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        md_lines.append(f"| {' | '.join(row)} |")
    (output_root / "main_table.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    with (output_root / "main_table.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def export_grouped_main_tables(
    entries: list[tuple[str, str, dict[str, Any]]],
    outputs_root: Path,
) -> None:
    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    for benchmark, method, summary in entries:
        grouped.setdefault(benchmark, {})[method] = summary
    for benchmark, method_to_summary in grouped.items():
        export_main_table(method_to_summary, outputs_root / benchmark / "aggregated")


def export_combined_main_table(
    entries: list[tuple[str, str, dict[str, Any]]],
    output_root: Path,
) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    headers = [
        "Benchmark",
        "Method",
        "Final Score",
        "Acceptance Precision",
        "Worst-Step Drop",
        "Avg Regression Rate",
    ]
    rows = [
        [
            benchmark,
            method,
            f"{summary['mean_final_best_score']:.4f}",
            f"{summary['mean_acceptance_precision']:.4f}",
            f"{summary['mean_worst_step_drop']:.4f}",
            f"{summary['mean_avg_regression_rate']:.4f}",
        ]
        for benchmark, method, summary in entries
    ]

    md_lines = [
        "| Benchmark | Method | Final Score | Acceptance Precision | Worst-Step Drop | Avg Regression Rate |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        md_lines.append(f"| {' | '.join(row)} |")
    (output_root / "combined_main_table.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    with (output_root / "combined_main_table.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def _find_outputs_root(path: Path) -> Path:
    resolved = path.resolve()
    for candidate in [resolved, *resolved.parents]:
        if candidate.name == "outputs":
            return candidate
    raise ValueError(f"could not locate outputs root for {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export markdown/csv tables from aggregated summaries.")
    parser.add_argument("--summary", action="append", default=[], help="Method=path/to/aggregate_summary.json")
    parser.add_argument(
        "--combined-summary",
        action="append",
        default=[],
        help="Benchmark:Method=path/to/aggregate_summary.json",
    )
    parser.add_argument("--output-root", default="")
    parser.add_argument("--combined-output-root", default="")
    args = parser.parse_args()

    if args.summary:
        method_to_summary: dict[str, dict[str, Any]] = {}
        for item in args.summary:
            method, raw_path = item.split("=", 1)
            method_to_summary[method] = json.loads(Path(raw_path).read_text(encoding="utf-8"))
        export_main_table(method_to_summary, Path(args.output_root))

    if args.combined_summary:
        entries: list[tuple[str, str, dict[str, Any]]] = []
        output_paths: list[Path] = []
        for item in args.combined_summary:
            benchmark_and_method, raw_path = item.split("=", 1)
            benchmark, method = benchmark_and_method.split(":", 1)
            path = Path(raw_path)
            entries.append((benchmark, method, json.loads(path.read_text(encoding="utf-8"))))
            output_paths.append(path)

        outputs_root = _find_outputs_root(output_paths[0])
        export_grouped_main_tables(entries, outputs_root)
        export_combined_main_table(entries, Path(args.combined_output_root or outputs_root / "combined"))


if __name__ == "__main__":
    main()
