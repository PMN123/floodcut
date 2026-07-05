"""RTFI reference point -> road segment matching.

LocalStore path (shapely). The PostGIS path is the equivalent KNN query in
PostGISStore.nearest_edge / api/db/schema.sql. Method per PHASE3_PLAN §risk:
nearest segment within max_m, with a name-token boost; low-confidence matches
are flagged rather than hidden, and the demo dataset allows manual correction.
"""
from __future__ import annotations

import re
from typing import Optional


def _norm_tokens(name: str) -> set[str]:
    stop = {"rd", "road", "st", "street", "ave", "avenue", "hwy", "highway",
            "the", "to", "of", "and"}
    return {t for t in re.split(r"[^a-z0-9]+", (name or "").lower()) if t and t not in stop}


def match_impact_to_edge(region: dict, lat: float, lon: float,
                         impact_name: str = "", max_m: float = 250.0) -> Optional[dict]:
    """Nearest edge to (lat, lon) within max_m; name-token overlap boosts confidence."""
    from shapely.geometry import LineString, Point

    pt = Point(lon, lat)
    best = None
    for e in region["edges"]:
        a, b = region["nodes"][e["a"]], region["nodes"][e["b"]]
        coords = e.get("geometry") or [[a["lon"], a["lat"]], [b["lon"], b["lat"]]]
        line = LineString(coords)
        # crude meters conversion adequate at county scale
        d_deg = line.distance(pt)
        d_m = d_deg * 111_320
        if best is None or d_m < best["distance_m"]:
            best = {"edge": e, "distance_m": round(d_m, 1)}
    if best is None or best["distance_m"] > max_m:
        return None
    overlap = _norm_tokens(impact_name) & _norm_tokens(best["edge"].get("name", ""))
    best["name_match"] = bool(overlap)
    best["confidence"] = "High" if (overlap and best["distance_m"] < 100) else (
        "Medium" if best["distance_m"] < 100 or overlap else "Low")
    return best
