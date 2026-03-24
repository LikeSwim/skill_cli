from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import default_repo_root


def load_iteration_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for record_path in sorted(path.glob("iteration_*/iteration.json")):
        records.append(json.loads(record_path.read_text(encoding="utf-8")))
    return records


def compute_auc(scores: list[float]) -> float:
    if not scores:
        return 0.0
    if len(scores) == 1:
        return scores[0]
    total = 0.0
    for index in range(1, len(scores)):
        total += (scores[index - 1] + scores[index]) / 2.0
    return total


def summarize_failures(records: list[dict[str, Any]]) -> dict[str, Any]:
    local_ci_failures = Counter()
    regression_rates: list[float] = []
    accepted = 0
    rejected = 0
    for record in records:
        if record.get("accepted"):
            accepted += 1
        elif record.get("proposal") is not None:
            rejected += 1
        local_ci = record.get("local_ci_report")
        if not local_ci:
            continue
        if "regression" in local_ci.get("enabled_checks", []):
            regression_rates.append(1.0 - float(local_ci["regression_pass_rate"]))
        for name in local_ci.get("failed_property_names", []):
            local_ci_failures[f"property:{name}"] += 1
        for case_id in local_ci.get("failed_mre_ids", []):
            local_ci_failures[f"mre:{case_id}"] += 1
        for case_id in local_ci.get("failed_regression_ids", []):
            local_ci_failures[f"regression:{case_id}"] += 1
    return {
        "accepted": accepted,
        "rejected": rejected,
        "average_regression_rate": sum(regression_rates) / len(regression_rates) if regression_rates else 0.0,
        "local_ci_failure_counts": dict(local_ci_failures),
    }


def print_markdown_summary(records: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    print("| Iteration | Target Skill | Proposer | Builder | Accepted | Score |")
    print("| --- | --- | --- | --- | --- | --- |")
    for record in records:
        target_skill = record.get("target_skill") or "-"
        score = (record.get("global_eval_report") or {}).get("score", "-")
        print(
            f"| {record['iteration']} | {target_skill} | {record.get('proposer_mode')} | "
            f"{record.get('builder_mode')} | {record['accepted']} | {score} |"
        )

    failure_summary = summarize_failures(records)
    scores = [float(item["score"]) for item in summary.get("scores_by_iteration", [])]
    print("\n## Aggregate")
    print(f"- accepted: {failure_summary['accepted']}")
    print(f"- rejected: {failure_summary['rejected']}")
    print(f"- average regression rate: {failure_summary['average_regression_rate']:.4f}")
    print(f"- AUC over iterations: {compute_auc(scores):.4f}")
    print(f"- reject reasons: {summary.get('reject_reasons_count', {})}")
    print(f"- checks usage: {summary.get('checks_usage_count', {})}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze one run of the evolution framework.")
    parser.add_argument(
        "--run-root",
        type=str,
        default=str(default_repo_root() / "outputs" / "officeqa_mini" / "full" / "runs" / "run_001"),
    )
    args = parser.parse_args()
    run_root = Path(args.run_root)
    records = load_iteration_records(run_root / "iterations")
    summary = json.loads((run_root / "summary.json").read_text(encoding="utf-8"))
    print_markdown_summary(records, summary)


if __name__ == "__main__":
    main()
