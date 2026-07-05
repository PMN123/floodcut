"""USGS Real-Time Flood Impact worker — the novelty anchor.

Fetches /referencepoints/flooding (currently-flooding reference points), saves
raw, and:
  1. records freshness,
  2. provides the gauge-height fallback for reservoir gauges whose IV series
     is empty (recorded as source 'rtfi_fallback'),
  3. reports flooding points per region (matched by gauge usgs_site) so live
     regions can badge genuinely-flooding impacts.

Usage:
  python ingest/fetch_rtfi.py
  python ingest/fetch_rtfi.py --from-file data/raw/2026-07-04_rtfi_flooding.json
"""
from __future__ import annotations

import argparse

from common import fetch_json, get_store, now_iso, save_raw_file, load_json_file

RTFI_FLOODING_URL = "https://api.waterdata.usgs.gov/rtfi-api/referencepoints/flooding"


def normalize(points: list[dict]) -> list[dict]:
    return [{
        "rtfi_id": p.get("id"), "site_name": p.get("site_name"),
        "nws_id": p.get("nws_id"), "nwis_id": p.get("nwis_id"),
        "rp_name": p.get("rp_name"), "lat": p.get("latitude"), "lon": p.get("longitude"),
        "threshold": p.get("rp_elevation"), "unit": p.get("unit"),
        "gage_height": p.get("gage_height"), "is_flooding": p.get("is_flooding"),
        "statement": (p.get("description") or "").replace("\n", " "),
    } for p in points if p.get("active")]


def run(from_file: str | None = None) -> dict:
    store = get_store()
    fetched = now_iso()
    try:
        payload = load_json_file(from_file) if from_file else fetch_json(RTFI_FLOODING_URL)
    except Exception as e:
        store.record_source_run("rtfi", "error", fetched, {"error": str(e)})
        raise
    if not from_file:
        save_raw_file("rtfi_flooding", RTFI_FLOODING_URL, payload, fetched)
        store.save_raw("rtfi", fetched, RTFI_FLOODING_URL, payload)
    points = normalize(payload)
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
            if site and site in by_site and gkey not in obs:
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
