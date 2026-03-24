from __future__ import annotations

import argparse

from app.config import load_config
from evolution.loop import run_evolution_loop
from experiments.run_suite import run_suite


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the skill evolution experiment framework.")
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", default="run_dev")
    parser.add_argument("--suite", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = load_config(args.config)
    if args.suite:
        aggregate = run_suite(config)
        print(f"aggregate summary written under: {config.aggregated_root}")
        print(f"mean_final_best_score={aggregate['mean_final_best_score']:.4f}")
        return

    _, _, summary = run_evolution_loop(config, run_id=args.run_id)
    print(f"run_id={args.run_id}")
    print(f"final_best_score={summary['final_best_score']:.4f}")
    print(f"summary path: {config.run_root(args.run_id) / 'summary.json'}")


if __name__ == "__main__":
    main()
