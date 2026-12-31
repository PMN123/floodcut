"""Gauge inputs shared by the offline view, cached feeds and live workers."""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path


def timestamp(value: object) -> datetime | None:
    """Parse an absolute instant. Never infer a missing offset from the host."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def stage_in_feet(value: object, unit: str | None = None) -> float | None:
    """Ignore missing-value codes and measurements in incompatible units."""
    if unit is not None and str(unit).strip().lower() not in ("ft", "feet", "foot"):
        return None
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) and number not in (-999, -9999, -999999) else None


def load_snapshot(path: str | Path) -> tuple[dict | list, str]:
    """Preserve the original retrieval timestamp when replaying a saved response."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if not isinstance(doc, dict) or not isinstance(doc.get("body"), (dict, list)):
        raise ValueError("Snapshot requires a body and _meta.fetched_at")
    meta = doc.get("_meta")
    fetched = meta.get("fetched_at") if isinstance(meta, dict) else None
    if timestamp(fetched) is None:
        raise ValueError("Snapshot requires a timezone-aware _meta.fetched_at")
    return doc["body"], fetched


def nwps_observation(payload: dict, lid: str) -> tuple[float, str]:
    """Read the requested gauge only. A fetch time is not an observation time."""
    if not isinstance(payload, dict) or str(payload.get("lid", "")).upper() != lid.upper():
        raise ValueError(f"Expected NWPS gauge {lid}")
    status = payload.get("status")
    observed = status.get("observed") if isinstance(status, dict) else None
    if not isinstance(observed, dict):
        raise ValueError(f"No NWPS observation for {lid}")
    value = stage_in_feet(observed.get("primary"), observed.get("primaryUnit"))
    valid = observed.get("validTime")
    if value is None or timestamp(valid) is None:
        raise ValueError(f"Missing or invalid NWPS observation for {lid}")
    return value, valid
