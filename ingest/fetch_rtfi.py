"""USGS Real-Time Flood Impact reference points.

RTFI carries a gauge height but no measurement timestamp. Store its retrieval
time as provenance and expose the height only as a fallback.

Usage:
  python ingest/fetch_rtfi.py
  python ingest/fetch_rtfi.py --from-file data/raw/2026-07-04_rtfi_flooding.json
"""
from __future__ import annotations

import argparse
from common import get_payload, get_store, now_iso, stage_in_feet, timestamp

RTFI_FLOODING_URL = "https://api.waterdata.usgs.gov/rtfi-api/referencepoints/flooding"


def normalize(points: list[dict]) -> list[dict]:
    return [{
        "rtfi_id": p.get("id"), "site_name": p.get("site_name"),
        "nws_id": p.get("nws_id"), "nwis_id": p.get("nwis_id"),
        "rp_name": p.get("rp_name"), "lat": p.get("latitude"), "lon": p.get("longitude"),
        "threshold": p.get("rp_elevation"), "unit": p.get("unit"),
        "gage_height": stage_in_feet(p.get("gage_height"), p.get("unit")),
        "is_flooding": p.get("is_flooding"),
        "statement": (p.get("description") or "").replace("\n", " "),
    } for p in points if p.get("active")]


def run(from_file: str | None = None) -> dict:
    store = get_store()
    try:
        payload, fetched = get_payload(RTFI_FLOODING_URL, "rtfi", "rtfi_flooding", from_file, store)
        if not isinstance(payload, list):
            raise ValueError("RTFI snapshot requires a list of reference points")
        points = normalize(payload)
    except Exception as e:
        store.record_source_run("rtfi", "error", now_iso(), {"error": str(e)})
        raise
    store.record_source_run("rtfi", "ok", fetched, {"flooding_points": len(points)})

    # gauge-height fallback for regions whose IV series is empty
    by_site: dict[str, float] = {}
    for p in points:
        if p["nwis_id"] and p["gage_height"] is not None:
            by_site[p["nwis_id"]] = p["gage_height"]
    fallbacks = 0
    for r in store.list_regions():
        region = store.get_region(r["id"])
        obs = store.latest_observations(r["id"])
        for gkey, g in region["gauges"].items():
            site = g.get("usgs_site")
            previous = obs.get(gkey)
            if previous and previous["source"] != "rtfi_fallback":
                continue  # An undated height must never displace a measured reading.
            old_time = timestamp(previous["ts"]) if previous else None
            if site in by_site and (old_time is None or timestamp(fetched) > old_time):
                store.save_observation(r["id"], gkey, by_site[site], fetched,
                                       "rtfi_fallback")
                fallbacks += 1
    return {"flooding_points": len(points), "fallback_observations": fallbacks,
            "fetched_at": fetched}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-file", default=None)
    args = ap.parse_args()
    print(run(args.from_file))
