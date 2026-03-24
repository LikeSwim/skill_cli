from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ExperimentConfig, load_config
from evolution.loop import run_evolution_loop
from experiments.aggregate_runs import aggregate_run_summaries


def run_suite(config: ExperimentConfig) -> dict[str, float | int | str]:
    for run_index in range(config.num_runs):
        run_id = f"run_{run_index + 1:03d}"
        _, _, summary = run_evolution_loop(config, run_id)
        print(f"{run_id}: final_best_score={summary['final_best_score']:.4f}")
    aggregate = aggregate_run_summaries(config.output_root)
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a repeated OfficeQA suite.")
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    config = load_config(args.config)
    aggregate = run_suite(config)
    print(
        "suite completed: "
        f"mean_final_best_score={aggregate['mean_final_best_score']:.4f}"
    )


if __name__ == "__main__":
    main()
