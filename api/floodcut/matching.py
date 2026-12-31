"""Experimental proximity matching for small local extracts. No closure inference."""
from __future__ import annotations

import math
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

    # Local equirectangular approximation around the reference point.
    # At 60 degrees latitude a degree of longitude spans half as many meters.
    scale = 111_320 * math.cos(math.radians(lat))
    pt = Point(0, 0)
    nearest, distance = None, math.inf
    for e in region["edges"]:
        a, b = region["nodes"][e["a"]], region["nodes"][e["b"]]
        coords = e.get("geometry") or [[a["lon"], a["lat"]], [b["lon"], b["lat"]]]
        line = LineString([((x - lon) * scale, (y - lat) * 111_320) for x, y in coords])
        d_m = line.distance(pt)
        if d_m < distance:
            nearest, distance = e, d_m
    if nearest is None or distance > max_m:
        return None
    overlap = _norm_tokens(impact_name) & _norm_tokens(nearest.get("name", ""))
    confidence = "High" if overlap and distance < 100 else (
        "Medium" if distance < 100 or overlap else "Low")
    return {"edge": nearest, "distance_m": round(distance, 1),
            "name_match": bool(overlap), "confidence": confidence}
