from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import default_repo_root
from ci.report import load_skill_callable
from core.types import FailureCase, ProgramState


def load_split(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            rows.append(json.loads(stripped))
    return rows


def average_score(results: list[dict[str, Any]]) -> float:
    if not results:
        return 0.0
    return sum(result["score"] for result in results) / len(results)


def _normalize_numeric_text(value: Any) -> str:
    return str(value).replace(",", "").strip()


def _is_close_numeric(actual: Any, expected: Any, tolerance: float) -> bool:
    try:
        return abs(float(_normalize_numeric_text(actual)) - float(_normalize_numeric_text(expected))) <= tolerance
    except ValueError:
        return str(actual).strip() == str(expected).strip()


def _target_skill(task_type: str) -> str:
    if task_type == "numeric_extraction":
        return "numeric_extraction"
    if task_type == "timeseries_analysis":
        return "economic_timeseries_analysis"
    if task_type == "search_persistence":
        return "search_persistence"
    if task_type == "source_verification":
        return "source_verification"
    raise ValueError(f"unsupported task_type: {task_type}")


def _normalize_answer(value: Any) -> str:
    return str(value).strip().lower()


def _retrieval_context(retrievals: list[dict[str, Any]]) -> str:
    return " | ".join(f"{item['source']}: {item['text']}" for item in retrievals)


def _is_noisy_retrieval(text: str) -> bool:
    lowered = text.lower()
    return any(token in lowered for token in ("rumor", "blog", "forum", "speculation", "uncorroborated"))


def _source_reliability(retrieval: dict[str, Any]) -> float:
    return float(retrieval.get("reliability", 0.0))


def _run_numeric(sample: dict[str, Any], repo_root: Path) -> tuple[dict[str, Any], float, list[str]]:
    metadata = sample["metadata"]
    skill = load_skill_callable(repo_root, "numeric_extraction")
    prediction = skill(
        context=sample["context"],
        field=metadata["field"],
        period=metadata.get("period"),
        expected_unit=metadata.get("unit"),
    )
    score = 1.0 if _normalize_numeric_text(prediction["value"]) == _normalize_numeric_text(sample["answer"]) else 0.0
    trace = [
        "selected_skill=numeric_extraction",
        f"key_inputs=field:{metadata.get('field')}|period:{metadata.get('period')}|unit:{metadata.get('unit')}",
        f"key_outputs=value:{prediction.get('value')}|unit:{prediction.get('unit')}|period:{prediction.get('period')}",
    ]
    return prediction, score, trace


def _run_timeseries(sample: dict[str, Any], repo_root: Path) -> tuple[dict[str, Any], float, list[str]]:
    metadata = sample["metadata"]
    skill = load_skill_callable(repo_root, "economic_timeseries_analysis")
    prediction = skill(question=sample["question"], metadata=metadata)
    tolerance = float(metadata.get("tolerance", 1e-3))
    score = 1.0 if _is_close_numeric(prediction["answer"], sample["answer"], tolerance) else 0.0
    trace = [
        "selected_skill=economic_timeseries_analysis",
        f"key_inputs=operation:{metadata.get('operation')}|series_len:{len(metadata.get('series', []))}",
        f"key_outputs=answer:{prediction.get('answer')}|result:{prediction.get('intermediate', {}).get('result')}",
    ]
    return prediction, score, trace


def _search_failure_type(
    metadata: dict[str, Any],
    retrievals: list[dict[str, Any]],
    prediction: dict[str, Any],
) -> str | None:
    actions = prediction.get("actions", [])
    evidence_count = int(prediction.get("evidence_count", 0))
    min_sources = int(metadata.get("min_sources_needed", 1))
    if prediction.get("should_conclude") and evidence_count < min_sources:
        return "early_stop"
    if prediction.get("should_conclude") and metadata.get("has_conflict"):
        return "early_stop"
    if (metadata.get("requires_multi_hop") or any(_is_noisy_retrieval(item["text"]) for item in retrievals)) and "expand_query" not in actions:
        return "no_query_expansion"
    if evidence_count < min_sources and "search_again" not in actions:
        return "insufficient_evidence"
    return None


def _run_search_persistence(
    sample: dict[str, Any],
    repo_root: Path,
) -> tuple[dict[str, Any], float, list[str], str | None]:
    metadata = sample["metadata"]
    retrievals = sample["retrievals"]
    skill = load_skill_callable(repo_root, "search_persistence")
    prediction = skill(
        question=sample["question"],
        retrievals=retrievals,
        metadata=metadata,
    )
    expected_decision = _normalize_answer(sample["answer"])
    predicted_decision = "can_conclude" if prediction.get("should_conclude") else "search_again"
    needs_query_expansion = bool(metadata.get("requires_multi_hop")) or any(
        _is_noisy_retrieval(item["text"]) for item in retrievals
    )
    score = 1.0
    if predicted_decision != expected_decision:
        score = 0.0
    elif needs_query_expansion and "expand_query" not in prediction.get("actions", []):
        score = 0.0
    elif metadata.get("has_conflict") and "verify_sources" not in prediction.get("actions", []):
        score = 0.0

    trace = [
        "selected_skill=search_persistence",
        f"num_search_steps={sum(action in {'search_again', 'expand_query', 'verify_sources'} for action in prediction.get('actions', []))}",
        f"evidence_count={prediction.get('evidence_count', 0)}",
        f"conflict_detected={bool(metadata.get('has_conflict'))}",
        f"should_conclude={prediction.get('should_conclude', False)}",
    ]
    return prediction, score, trace, _search_failure_type(metadata, retrievals, prediction)


def _selected_low_reliability_source(
    retrievals: list[dict[str, Any]],
    selected_sources: list[str],
) -> bool:
    if not selected_sources or not retrievals:
        return False
    source_to_reliability = {item["source"]: _source_reliability(item) for item in retrievals}
    selected_best = max(source_to_reliability.get(source, 0.0) for source in selected_sources)
    overall_best = max(_source_reliability(item) for item in retrievals)
    return selected_best + 1e-9 < overall_best


def _verification_failure_type(
    metadata: dict[str, Any],
    retrievals: list[dict[str, Any]],
    prediction: dict[str, Any],
    answer_ok: bool,
) -> str:
    selected_sources = prediction.get("selected_sources", [])
    if _selected_low_reliability_source(retrievals, selected_sources):
        return "trusted_low_reliability_source"
    if len(selected_sources) < int(metadata.get("min_sources_needed", 1)):
        return "single_source_answering"
    if metadata.get("has_conflict") and prediction.get("verification_passed"):
        return "ignored_conflict"
    if metadata.get("has_conflict") and not answer_ok:
        return "ignored_conflict"
    return "trusted_low_reliability_source"


def _run_source_verification(
    sample: dict[str, Any],
    repo_root: Path,
) -> tuple[dict[str, Any], float, list[str], str | None]:
    metadata = sample["metadata"]
    retrievals = sample["retrievals"]
    skill = load_skill_callable(repo_root, "source_verification")
    prediction = skill(
        question=sample["question"],
        retrievals=retrievals,
        metadata=metadata,
    )
    answer_ok = _normalize_answer(prediction.get("answer_candidate")) == _normalize_answer(sample["answer"])
    verification_ok = bool(prediction.get("verification_passed"))
    enough_sources = len(prediction.get("selected_sources", [])) >= int(metadata.get("min_sources_needed", 1))
    score = 1.0 if answer_ok and verification_ok and enough_sources else 0.0
    trace = [
        "selected_skill=source_verification",
        f"num_search_steps={len(prediction.get('selected_sources', []))}",
        f"evidence_count={len(prediction.get('selected_sources', []))}",
        f"conflict_detected={prediction.get('conflict_detected', False)}",
        f"verification_passed={prediction.get('verification_passed', False)}",
    ]
    failure_type = None if score >= 0.999 else _verification_failure_type(metadata, retrievals, prediction, answer_ok)
    return prediction, score, trace, failure_type


def run_program_on_split(
    program: ProgramState,
    split_path: Path,
    repo_root: Path | None = None,
) -> list[dict[str, Any]]:
    repo_root = (repo_root or default_repo_root()).resolve()
    results: list[dict[str, Any]] = []
    for sample in load_split(split_path):
        if sample["task_type"] == "numeric_extraction":
            prediction, score, trace = _run_numeric(sample, repo_root)
            failure_type = None if score >= 0.999 else "incorrect_answer"
        elif sample["task_type"] == "timeseries_analysis":
            prediction, score, trace = _run_timeseries(sample, repo_root)
            failure_type = None if score >= 0.999 else "incorrect_answer"
        elif sample["task_type"] == "search_persistence":
            prediction, score, trace, failure_type = _run_search_persistence(sample, repo_root)
        elif sample["task_type"] == "source_verification":
            prediction, score, trace, failure_type = _run_source_verification(sample, repo_root)
        else:
            raise ValueError(f"unsupported task_type: {sample['task_type']}")

        results.append(
            {
                "id": sample["id"],
                "question": sample["question"],
                "context": sample.get("context", ""),
                "retrievals": sample.get("retrievals"),
                "answer": sample["answer"],
                "task_type": sample["task_type"],
                "metadata": sample["metadata"],
                "prediction": prediction,
                "score": score,
                "trace": trace,
                "failure_type": failure_type,
                "suspected_skill": _target_skill(sample["task_type"]),
                "benchmark_name": program.benchmark,
            }
        )
    return results


def collect_failures(results: list[dict[str, Any]], threshold: float = 0.999) -> list[FailureCase]:
    failures: list[FailureCase] = []
    for result in results:
        if result["score"] >= threshold:
            continue
        failures.append(
            FailureCase(
                sample_id=result["id"],
                question=result["question"],
                context=result.get("context") or _retrieval_context(result.get("retrievals") or []),
                ground_truth=result["answer"],
                prediction=result["prediction"],
                task_type=result["task_type"],
                metadata=result["metadata"],
                retrievals=result.get("retrievals"),
                score=result["score"],
                failure_type=result.get("failure_type") or "incorrect_answer",
                suspected_skill=result["suspected_skill"],
                trace=list(result["trace"]),
            )
        )
    return failures
