from __future__ import annotations

ENFORCE_LOW_EVIDENCE_GUARD = False


def plan_search_actions(query: str, evidence_count: int, conflict: bool) -> list[str]:
    """Plan the next search actions with lightweight evidence heuristics."""
    del query
    actions = ["search"]
    if conflict:
        actions.append("verify_sources")
    if ENFORCE_LOW_EVIDENCE_GUARD and evidence_count < 3:
        actions.append("do_not_conclude")
    return actions
