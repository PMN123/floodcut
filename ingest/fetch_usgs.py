"""USGS Instantaneous Values worker — live gauge stages for a region.

Usage:
  python ingest/fetch_usgs.py --region erwin_tn
  python ingest/fetch_usgs.py --region erwin_tn --from-file data/raw/2026-07-04_usgs_iv_03465500.json

Reservoir quirk (documented in docs/REGION_LOCK.md): some reservoir sites
return an empty IV series for 00065/62615; the RTFI worker provides a
gage-height fallback for those, recorded as source 'rtfi_fallback'.
"""
from __future__ import annotations

import argparse

from common import fetch_json, get_store, now_iso, save_raw_file, load_json_file

IV_URL = ("https://waterservices.usgs.gov/nwis/iv/?format=json&sites={site}"
          "&parameterCd=00065,62615&siteStatus=all")


def parse_iv(payload: dict) -> list[dict]:
    """WaterML JSON -> [{site, value, ts, variable}]. Tolerates empty series."""
    out = []
    ts_list = (payload.get("value", {}) or {}).get("timeSeries", [])
    for ts in ts_list:
        site = ts["sourceInfo"]["siteCode"][0]["value"]
        var = ts["variable"]["variableName"]
        for block in ts.get("values", []):
            for v in block.get("value", []):
                out.append({"site": site, "value": float(v["value"]),
                            "ts": v["dateTime"], "variable": var,
                            "qualifiers": v.get("qualifiers", [])})
    return out


def run(region_id: str, from_file: str | None = None) -> dict:
    store = get_store()
    region = store.get_region(region_id)
    if not region:
        raise SystemExit(f"unknown region {region_id}")
    fetched, saved = now_iso(), 0
    for gkey, g in region["gauges"].items():
        site = g.get("usgs_site")
        if not site:
            continue
        url = IV_URL.format(site=site)
        try:
            payload = load_json_file(from_file) if from_file else fetch_json(url)
        except Exception as e:
            store.record_source_run("usgs_iv", "error", fetched,
                                    {"site": site, "error": str(e)})
            continue
        if not from_file:
            save_raw_file(f"usgs_iv_{site}", url, payload, fetched)
            store.save_raw("usgs_iv", fetched, url, payload)
        readings = parse_iv(payload) if isinstance(payload, dict) and "value" in payload else []
        if readings:
            latest = readings[-1]
            store.save_observation(region_id, gkey, latest["value"],
                                   latest["ts"], "usgs_iv")
            store.record_source_run("usgs_iv", "ok", fetched,
                                    {"site": site, "value": latest["value"],
                                     "ts": latest["ts"]})
            saved += 1
        else:
            store.record_source_run(
                "usgs_iv", "fallback", fetched,
                {"site": site,
                 "reason": "empty IV series; RTFI gage_height fallback applies"})
    return {"region": region_id, "gauges_saved": saved, "fetched_at": fetched}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--from-file", default=None,
                    help="parse a cached raw snapshot instead of fetching (offline test)")
    args = ap.parse_args()
    print(run(args.region, args.from_file))
