from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_config
from evolution.loop import run_evolution_loop


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    config = load_config(repo_root / "configs" / "officeqa_full.yaml")
    _, _, summary = run_evolution_loop(config, run_id="run_dev")
    print(
        "officeqa_mini completed: "
        f"accepted={summary['num_accepted']} "
        f"final_best_score={summary['final_best_score']:.2f}"
    )


if __name__ == "__main__":
    main()
