"""NWS/NWPS worker — observed status + forecast hydrograph per gauge.

Fetches api.water.noaa.gov/nwps/v1/gauges/{lid} (categories, observed status)
and /gauges/{lid}/stageflow/forecast (forecast series -> true forecast
time-to-threshold via engine.forecast_crossing).

Usage:
  python ingest/fetch_nws.py --region erwin_tn
  python ingest/fetch_nws.py --region erwin_tn --from-file data/raw/2026-07-04_nwps_embt1.json
"""
from __future__ import annotations

import argparse

from common import fetch_json, get_store, now_iso, save_raw_file, load_json_file

GAUGE_URL = "https://api.water.noaa.gov/nwps/v1/gauges/{lid}"
FCST_URL = "https://api.water.noaa.gov/nwps/v1/gauges/{lid}/stageflow/forecast"


def run(region_id: str, from_file: str | None = None) -> dict:
    store = get_store()
    region = store.get_region(region_id)
    if not region:
        raise SystemExit(f"unknown region {region_id}")
    fetched, saved_obs, saved_fc = now_iso(), 0, 0
    for gkey, g in region["gauges"].items():
        lid = g.get("nws_lid")
        if not lid:
            continue
        # ---- observed status + categories
        try:
            payload = (load_json_file(from_file) if from_file
                       else fetch_json(GAUGE_URL.format(lid=lid)))
        except Exception as e:
            store.record_source_run("nwps", "error", fetched, {"lid": lid, "error": str(e)})
            continue
        if not from_file:
            save_raw_file(f"nwps_{lid.lower()}", GAUGE_URL.format(lid=lid), payload, fetched)
            store.save_raw("nwps", fetched, GAUGE_URL.format(lid=lid), payload)
        obs = (payload.get("status") or {}).get("observed") or {}
        if obs.get("primary") is not None:
            store.save_observation(region_id, gkey, float(obs["primary"]),
                                   obs.get("validTime", fetched), "nwps_observed")
            saved_obs += 1
        store.record_source_run("nwps", "ok", fetched, {
            "lid": lid, "observed": obs.get("primary"),
            "observed_time": obs.get("validTime"),
            "flood_category": payload.get("ObservedFloodCategory")})
        # ---- forecast series
        if from_file:
            continue
        try:
            fc = fetch_json(FCST_URL.format(lid=lid))
        except Exception as e:
            store.record_source_run("nwps_forecast", "error", fetched,
                                    {"lid": lid, "error": str(e)})
            continue
        series = [{"validTime": p.get("validTime"), "primary": p.get("primary")}
                  for p in fc.get("data", [])]
        if series:
            store.save_forecast(region_id, gkey, fc.get("issuedTime", fetched), series)
            saved_fc += 1
            store.record_source_run("nwps_forecast", "ok", fetched,
                                    {"lid": lid, "points": len(series)})
        else:
            store.record_source_run("nwps_forecast", "fallback", fetched, {
                "lid": lid,
                "reason": "no forecast points issued; UI falls back to "
                          "replay/observed-trend with a limitation label"})
    return {"region": region_id, "observations": saved_obs,
            "forecasts": saved_fc, "fetched_at": fetched}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--from-file", default=None)
    args = ap.parse_args()
    print(run(args.region, args.from_file))
