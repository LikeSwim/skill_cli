from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ExperimentConfig, default_repo_root, load_config


def aggregate_run_summaries(output_root: Path) -> dict[str, Any]:
    summaries = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((output_root / "runs").glob("*/summary.json"))
    ]
    if not summaries:
        raise ValueError(f"no run summaries found under {output_root}")

    final_scores = [summary["final_best_score"] for summary in summaries]
    acceptance_precisions = [summary["acceptance_precision"] for summary in summaries]
    worst_step_drops = [summary["worst_step_drop"] for summary in summaries]
    avg_regression_rates = [summary["avg_regression_rate"] for summary in summaries]

    aggregate = {
        "experiment_name": summaries[0]["experiment_name"],
        "benchmark_name": summaries[0]["benchmark_name"],
        "num_runs": len(summaries),
        "mean_final_best_score": statistics.mean(final_scores),
        "std_final_best_score": statistics.stdev(final_scores) if len(final_scores) > 1 else 0.0,
        "mean_acceptance_precision": statistics.mean(acceptance_precisions),
        "mean_worst_step_drop": statistics.mean(worst_step_drops),
        "mean_avg_regression_rate": statistics.mean(avg_regression_rates),
    }
    output_path = output_root / "aggregated" / "aggregate_summary.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(aggregate, indent=2, ensure_ascii=True), encoding="utf-8")
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate repeated-run summaries.")
    parser.add_argument("--config", type=str, default="")
    parser.add_argument("--output-root", type=str, default="")
    args = parser.parse_args()
    if args.config:
        config = load_config(args.config)
        output_root = config.output_root
    else:
        output_root = Path(args.output_root or default_repo_root() / "outputs" / "officeqa_mini" / "full")
    aggregate = aggregate_run_summaries(output_root)
    print(
        "aggregate completed: "
        f"mean_final_best_score={aggregate['mean_final_best_score']:.4f}"
    )


if __name__ == "__main__":
    main()
