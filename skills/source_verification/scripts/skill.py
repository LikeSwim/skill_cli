from __future__ import annotations

import re
from collections import Counter

PREFER_HIGH_RELIABILITY_SOURCES = False
REQUIRE_MULTI_SOURCE_SUPPORT = False
BLOCK_UNRESOLVED_CONFLICT = False


def verify_sources(
    question: str,
    retrievals: list[dict],
    metadata: dict,
) -> dict:
    """Verify an answer candidate by selecting and comparing candidate sources."""
    del question
    required_sources = max(1, int(metadata.get("min_sources_needed", 1)))
    ranked = sorted(retrievals, key=_reliability, reverse=True) if PREFER_HIGH_RELIABILITY_SOURCES else list(retrievals)
    selection_size = required_sources if REQUIRE_MULTI_SOURCE_SUPPORT else 1
    selected = ranked[:selection_size]

    answers = [(item["source"], _extract_answer(item.get("text", "")), _reliability(item)) for item in selected]
    normalized_answers = [answer.lower() for _, answer, _ in answers if answer]
    answer_counts = Counter(normalized_answers)
    conflict_detected = len(set(normalized_answers)) > 1

    answer_candidate = None
    if answers:
        answer_candidate = _choose_answer(answers)

    if not selected:
        verification_passed = False
        reason = "no_sources_selected"
    elif conflict_detected:
        if BLOCK_UNRESOLVED_CONFLICT:
            verification_passed = max(answer_counts.values(), default=0) >= 2 and len(selected) >= required_sources
        else:
            verification_passed = True
        reason = "conflict_detected"
    else:
        verification_passed = len(selected) >= required_sources if REQUIRE_MULTI_SOURCE_SUPPORT else True
        reason = "single_consistent_answer"

    return {
        "selected_sources": [item["source"] for item in selected],
        "conflict_detected": conflict_detected,
        "verification_passed": verification_passed,
        "answer_candidate": answer_candidate,
        "reason": reason,
    }


def _extract_answer(text: str) -> str | None:
    match = re.search(r"answer\s*:\s*([^.;,\n]+)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None


def _choose_answer(answers: list[tuple[str, str | None, float]]) -> str | None:
    viable = [item for item in answers if item[1]]
    if not viable:
        return None
    if PREFER_HIGH_RELIABILITY_SOURCES:
        viable.sort(key=lambda item: (item[2], item[1] or ""), reverse=True)
        return viable[0][1]
    return viable[0][1]


def _reliability(retrieval: dict) -> float:
    return float(retrieval.get("reliability", 0.0))
