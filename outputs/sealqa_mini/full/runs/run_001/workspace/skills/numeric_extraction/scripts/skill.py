from __future__ import annotations

import re

ENABLE_FIELD_MATCH = False
ENABLE_PERIOD_MATCH = False
ENABLE_EXPECTED_UNIT_RECOVERY = False

NUMBER_PATTERN = re.compile(
    r"(?P<value>\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>%|percent|billion|million|thousand|index|points|basis points|bps|\$)?",
    re.IGNORECASE,
)

UNIT_ALIASES = {
    "percent": ["percent", "%"],
    "billion": ["billion", "bn"],
    "million": ["million", "mn"],
    "thousand": ["thousand"],
    "index": ["index"],
    "points": ["points"],
    "basis points": ["basis points", "bps"],
    "$": ["$", "dollar", "dollars"],
}

PERIOD_TOKENS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]


def extract_numeric(
    context: str,
    field: str,
    period: str | None = None,
    expected_unit: str | None = None,
) -> dict[str, str | None]:
    """Extract a numeric mention using lightweight ranking heuristics."""
    candidates = list(NUMBER_PATTERN.finditer(context))
    if not candidates:
        return {"value": "", "unit": expected_unit, "period": period, "source_span": None}

    field_tokens = [token for token in re.split(r"[^a-z0-9]+", field.lower()) if token]
    expected_unit = _normalize_unit(expected_unit)
    scored: list[tuple[float, int, dict[str, str | None]]] = []
    for match in candidates:
        window = _window(context, match.start(), match.end())
        clause = _clause(context, match.start(), match.end()).lower()
        unit = _normalize_unit(match.group("unit")) or _recover_unit(window)
        score = 0.0
        local_window = _window(context, match.start(), match.end(), radius=14).lower()
        if ENABLE_FIELD_MATCH:
            score += sum(3.5 for token in field_tokens if token in clause)
            score += sum(_proximity_score(context.lower(), token, match.start(), 20, 3.0) for token in field_tokens)
        if ENABLE_PERIOD_MATCH and period:
            if period.lower() in clause:
                score += 10.0
            if period.lower() in local_window:
                score += 8.0
            score += _proximity_score(context.lower(), period.lower(), match.start(), 14, 4.0)
            score -= 5.0 * sum(1 for token in PERIOD_TOKENS if token != period.lower() and token in clause)
            score -= 4.0 * sum(
                1 for token in PERIOD_TOKENS if token != period.lower() and token in local_window
            )
        if ENABLE_EXPECTED_UNIT_RECOVERY and expected_unit:
            if unit == expected_unit:
                score += 2.0
            elif any(
                _proximity_score(context.lower(), alias, match.start(), 12, 2.0)
                for alias in UNIT_ALIASES.get(expected_unit, [])
            ):
                unit = expected_unit
                score += 2.0

        scored.append(
            (
                score,
                -match.start(),
                {
                    "value": match.group("value").replace(",", ""),
                    "unit": unit or (expected_unit if ENABLE_EXPECTED_UNIT_RECOVERY else None),
                    "period": period,
                    "source_span": match.group(0).strip() or window.strip(),
                },
            )
        )

    best = max(scored, key=lambda item: (item[0], item[1]))[2]
    if not best["source_span"]:
        best["source_span"] = context[:40].strip()
    return best


def _window(context: str, start: int, end: int, radius: int = 48) -> str:
    left = max(0, start - radius)
    right = min(len(context), end + radius)
    return context[left:right]


def _clause(context: str, start: int, end: int) -> str:
    left = context.rfind(",", 0, start)
    right = context.find(",", end)
    if left == -1:
        left = 0
    else:
        left += 1
    if right == -1:
        right = len(context)
    return context[left:right]


def _normalize_unit(raw_unit: str | None) -> str | None:
    if raw_unit is None:
        return None
    lowered = raw_unit.lower().strip()
    for canonical, aliases in UNIT_ALIASES.items():
        if lowered in aliases:
            return canonical
    return lowered


def _recover_unit(window: str) -> str | None:
    lowered = window.lower()
    for canonical, aliases in UNIT_ALIASES.items():
        if any(alias in lowered for alias in aliases):
            return canonical
    return None


def _proximity_score(
    text: str,
    needle: str,
    anchor: int,
    max_distance: int,
    weight: float,
) -> float:
    positions: list[int] = []
    start = 0
    while True:
        index = text.find(needle, start)
        if index == -1:
            break
        positions.append(index)
        start = index + 1
    if not positions:
        return 0.0
    nearest = min(abs(anchor - position) for position in positions)
    if nearest > max_distance:
        return 0.0
    return weight * (max_distance - nearest + 1) / max_distance
