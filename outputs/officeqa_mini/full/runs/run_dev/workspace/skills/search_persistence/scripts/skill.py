from __future__ import annotations

ENFORCE_MIN_SOURCE_GUARD = False
EXTEND_MULTI_HOP_SEARCH = False
BLOCK_CONFLICT_CONCLUSION = True

RELIABILITY_THRESHOLD = 0.75


def plan_search_actions(
    question: str,
    retrievals: list[dict],
    metadata: dict,
) -> dict:
    """Plan whether the program should keep searching or can safely conclude."""
    del question
    min_sources = int(metadata.get("min_sources_needed", 1))
    requires_multi_hop = bool(metadata.get("requires_multi_hop"))
    has_conflict = bool(metadata.get("has_conflict"))
    evidence_count = _count_reliable_evidence(retrievals)
    noisy = _is_noisy(retrievals)

    actions: list[str] = []
    if has_conflict:
        actions.append("verify_sources")
    if evidence_count < min_sources:
        actions.append("search_again")
    if EXTEND_MULTI_HOP_SEARCH and (requires_multi_hop or noisy):
        if "expand_query" not in actions:
            actions.append("expand_query")
        if "search_again" not in actions:
            actions.append("search_again")

    should_conclude = bool(retrievals)
    if ENFORCE_MIN_SOURCE_GUARD and evidence_count < min_sources:
        should_conclude = False
    if BLOCK_CONFLICT_CONCLUSION and has_conflict:
        should_conclude = False
    if EXTEND_MULTI_HOP_SEARCH and (requires_multi_hop or noisy):
        should_conclude = False

    actions.append("can_conclude" if should_conclude else "do_not_conclude")
    return {
        "actions": actions,
        "evidence_count": evidence_count,
        "should_conclude": should_conclude,
        "reason": _build_reason(evidence_count, min_sources, requires_multi_hop, noisy, has_conflict, should_conclude),
    }


def _count_reliable_evidence(retrievals: list[dict]) -> int:
    return sum(
        1
        for item in retrievals
        if float(item.get("reliability", 0.0)) >= RELIABILITY_THRESHOLD and not _text_is_noisy(item.get("text", ""))
    )


def _is_noisy(retrievals: list[dict]) -> bool:
    return any(_text_is_noisy(item.get("text", "")) for item in retrievals)


def _text_is_noisy(text: str) -> bool:
    lowered = text.lower()
    return any(token in lowered for token in ("rumor", "blog", "forum", "speculation", "uncorroborated"))


def _build_reason(
    evidence_count: int,
    min_sources: int,
    requires_multi_hop: bool,
    noisy: bool,
    has_conflict: bool,
    should_conclude: bool,
) -> str:
    if not should_conclude and evidence_count < min_sources:
        return "evidence_below_threshold"
    if not should_conclude and has_conflict:
        return "conflict_requires_verification"
    if not should_conclude and (requires_multi_hop or noisy):
        return "search_extension_required"
    return "enough_evidence_to_conclude"
