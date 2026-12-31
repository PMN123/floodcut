"""Validate region bundles before a store exposes them to the API."""
from __future__ import annotations

import math

from .engine import REPLAY_HOURS

REQUIRED_KEYS = ["id", "name", "mode", "integrity_banner", "gauges", "nodes",
                 "edges", "impacts", "facilities", "sources"]
VALID_MODES = {"replay", "live"}


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def validate_region(doc: dict) -> list[str]:
    """Returns a list of problems (empty = valid)."""
    problems = []
    for k in REQUIRED_KEYS:
        if k not in doc:
            problems.append(f"missing key: {k}")
    if doc.get("mode") not in VALID_MODES:
        problems.append(f"mode must be one of {VALID_MODES}")
    if doc.get("mode") == "replay":
        horizons = doc.get("horizons", [0, 3, 6, 12, 24]) or []
        if (not horizons or not all(map(_number, horizons)) or horizons[0] != 0
                or horizons[-1] != REPLAY_HOURS or any(a >= b for a, b in zip(horizons, horizons[1:]))):
            problems.append("replay horizons must increase from 0 to 24 hours")
        for gid, gauge in doc.get("gauges", {}).items():
            series = gauge.get("series") or []
            if len(series) != len(horizons) or not all(map(_number, series)):
                problems.append(f"gauge {gid}: expected a finite stage at each horizon")
    node_keys = set(doc.get("nodes", {}).keys())
    for e in doc.get("edges", []):
        if e.get("a") not in node_keys or e.get("b") not in node_keys:
            problems.append(f"edge {e.get('name')}: unknown node {e.get('a')}/{e.get('b')}")
        if not _number(e.get("min")) or e["min"] < 0:
            problems.append(f"edge {e.get('name')}: expected nonnegative travel minutes")
        rp = e.get("rp")
        if rp and rp not in doc.get("impacts", {}):
            problems.append(f"edge {e.get('name')}: unknown impact point {rp}")
    for rid, rp in doc.get("impacts", {}).items():
        if rp.get("gauge") not in doc.get("gauges", {}):
            problems.append(f"impact {rid}: unknown gauge {rp.get('gauge')}")
        if not _number(rp.get("thr")):
            problems.append(f"impact {rid}: expected finite threshold")
    for f in doc.get("facilities", []):
        if f.get("node") not in node_keys:
            problems.append(f"facility {f.get('name')}: unknown node {f.get('node')}")
    for key in ("iso_facilities", "community_nodes"):
        for node in doc.get(key, []):
            if node not in node_keys:
                problems.append(f"{key}: unknown node {node}")
    if doc.get("ems_origin") and doc["ems_origin"] not in node_keys:
        problems.append("ems_origin not in nodes")
    return problems
