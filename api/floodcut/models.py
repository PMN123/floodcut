"""Region bundle schema + validation.

A region bundle (data/regions/<id>/region.json) is the unit of deployment:
gauges, road graph, impact points, facilities, sources, and integrity labels.
Bundles are produced by hand (narrative regions) or by ingest/build_region.py
(live regions), and loaded into the store by `python -m floodcut.seed`.
"""
from __future__ import annotations

REQUIRED_KEYS = ["id", "name", "mode", "integrity_banner", "gauges", "nodes",
                 "edges", "impacts", "facilities", "sources"]
VALID_MODES = {"replay", "live"}


def validate_region(doc: dict) -> list[str]:
    """Returns a list of problems (empty = valid)."""
    problems = []
    for k in REQUIRED_KEYS:
        if k not in doc:
            problems.append(f"missing key: {k}")
    if doc.get("mode") not in VALID_MODES:
        problems.append(f"mode must be one of {VALID_MODES}")
    for gid, g in doc.get("gauges", {}).items():
        if "series" not in g or len(g["series"]) != len(doc.get("horizons", [0, 3, 6, 12, 24])):
            problems.append(f"gauge {gid}: series length must match horizons")
    node_keys = set(doc.get("nodes", {}).keys())
    for e in doc.get("edges", []):
        if e["a"] not in node_keys or e["b"] not in node_keys:
            problems.append(f"edge {e.get('name')}: unknown node {e['a']}/{e['b']}")
        rp = e.get("rp")
        if rp and rp not in doc.get("impacts", {}):
            problems.append(f"edge {e.get('name')}: unknown impact point {rp}")
    for rid, rp in doc.get("impacts", {}).items():
        if rp.get("gauge") not in doc.get("gauges", {}):
            problems.append(f"impact {rid}: unknown gauge {rp.get('gauge')}")
        if "thr" not in rp:
            problems.append(f"impact {rid}: missing threshold thr")
    for f in doc.get("facilities", []):
        if f["node"] not in node_keys:
            problems.append(f"facility {f.get('name')}: unknown node {f['node']}")
    if doc.get("ems_origin") and doc["ems_origin"] not in node_keys:
        problems.append("ems_origin not in nodes")
    return problems
