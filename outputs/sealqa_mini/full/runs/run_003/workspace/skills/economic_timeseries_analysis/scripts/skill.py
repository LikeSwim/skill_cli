from __future__ import annotations

USE_CORRECT_GROWTH_FORMULA = False
USE_CORRECT_INFLATION_FORMULA = True
ALIGN_BY_PERIOD = False


def compute_growth_rate(start_value: float, end_value: float) -> float:
    if start_value == 0:
        raise ValueError("start_value must be non-zero")
    return (end_value - start_value) / start_value


def inflation_adjust(nominal: float, cpi_base: float, cpi_current: float) -> float:
    if cpi_current == 0:
        raise ValueError("cpi_current must be non-zero")
    return nominal * (cpi_base / cpi_current)


def analyze_timeseries(question: str, metadata: dict) -> dict:
    """Run a small structured timeseries analysis with explicit intermediate state."""
    operation = metadata.get("operation")
    try:
        if operation == "growth_rate":
            start_value, end_value = _select_growth_values(metadata)
            result = (
                compute_growth_rate(start_value, end_value)
                if USE_CORRECT_GROWTH_FORMULA
                else _legacy_growth_rate(start_value, end_value)
            )
            inputs = {
                "question": question,
                "start_value": start_value,
                "end_value": end_value,
                "start_period": metadata.get("start_period"),
                "end_period": metadata.get("end_period"),
            }
        elif operation == "inflation_adjust":
            nominal = float(metadata["nominal"])
            cpi_base = float(metadata["cpi_base"])
            cpi_current = float(metadata["cpi_current"])
            result = (
                inflation_adjust(nominal, cpi_base, cpi_current)
                if USE_CORRECT_INFLATION_FORMULA
                else _legacy_inflation_adjust(nominal, cpi_base, cpi_current)
            )
            inputs = {
                "question": question,
                "nominal": nominal,
                "cpi_base": cpi_base,
                "cpi_current": cpi_current,
            }
        else:
            raise ValueError(f"unsupported operation: {operation}")
    except (KeyError, TypeError, ValueError) as exc:
        return {
            "answer": "error",
            "intermediate": {
                "operation": operation,
                "inputs": metadata,
                "result": None,
                "error": str(exc),
            },
        }

    return {
        "answer": f"{result:.4f}",
        "intermediate": {
            "operation": operation,
            "inputs": inputs,
            "result": round(result, 6),
        },
    }


def _select_growth_values(metadata: dict) -> tuple[float, float]:
    series = metadata.get("series")
    if not isinstance(series, list) or len(series) < 2:
        raise ValueError("series must contain at least two points")
    if ALIGN_BY_PERIOD and metadata.get("start_period") and metadata.get("end_period"):
        by_period = {point["period"]: float(point["value"]) for point in series}
        return by_period[metadata["start_period"]], by_period[metadata["end_period"]]
    return float(series[0]["value"]), float(series[-1]["value"])


def _legacy_growth_rate(start_value: float, end_value: float) -> float:
    if end_value == 0:
        raise ValueError("end_value must be non-zero")
    return (end_value - start_value) / end_value


def _legacy_inflation_adjust(nominal: float, cpi_base: float, cpi_current: float) -> float:
    if cpi_base == 0:
        raise ValueError("cpi_base must be non-zero")
    return nominal * (cpi_current / cpi_base)
