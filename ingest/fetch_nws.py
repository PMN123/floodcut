"""Load NWPS observations and, on explicit fetches, forecast hydrographs.

    python ingest/fetch_nws.py --region erwin_tn
    python ingest/fetch_nws.py --region erwin_tn --from-file data/raw/2026-07-04_nwps_embt1.json
"""
from __future__ import annotations

import argparse

from common import get_payload, get_store, now_iso, stage_in_feet, timestamp
from floodcut.measurements import nwps_observation

GAUGE_URL = "https://api.water.noaa.gov/nwps/v1/gauges/{lid}"
FCST_URL = GAUGE_URL + "/stageflow/forecast"


def parse_forecast(payload: dict) -> tuple[str, list[dict]]:
    if not isinstance(payload, dict):
        raise ValueError("Expected a NWPS forecast object")
    issued = payload.get("issuedTime")
    if timestamp(issued) is None:
        raise ValueError("Missing or invalid forecast issue time")
    series = []
    for point in payload.get("data") or []:
        if not isinstance(point, dict) or timestamp(point.get("validTime")) is None:
            continue
        unit = point.get("primaryUnit") or payload.get("primaryUnits")
        value = stage_in_feet(point.get("primary"), unit)
        if value is not None:
            series.append({"validTime": point["validTime"], "primary": value})
    if not series:
        raise ValueError("No valid forecast points")
    return issued, series


def run(region_id: str, from_file: str | None = None) -> dict:
    store = get_store()
    region = store.get_region(region_id)
    if not region:
        raise SystemExit(f"unknown region {region_id}")
    fetched, saved_obs, saved_fc = now_iso(), 0, 0
    for gkey, gauge in region["gauges"].items():
        lid = gauge.get("nws_lid")
        if not lid:
            continue
        try:
            payload, fetched = get_payload(
                GAUGE_URL.format(lid=lid), "nwps", f"nwps_{lid.lower()}", from_file, store)
        except Exception as exc:
            store.record_source_run("nwps", "error", now_iso(), {"lid": lid, "error": str(exc)})
        else:
            try:
                value, observed_at = nwps_observation(payload, lid)
            except ValueError as exc:
                store.record_source_run("nwps", "fallback", fetched, {"lid": lid, "reason": str(exc)})
            else:
                store.save_observation(region_id, gkey, value, observed_at, "nwps_observed")
                saved_obs += 1
                store.record_source_run("nwps", "ok", fetched, {
                    "lid": lid, "observed": value, "observed_time": observed_at,
                    "flood_category": payload.get("ObservedFloodCategory")})
        if from_file:
            continue

        # A missing observation needn't suppress an independently issued forecast.
        try:
            forecast, fetched = get_payload(
                FCST_URL.format(lid=lid), "nwps_forecast", f"nwps_{lid.lower()}_forecast", None, store)
        except Exception as exc:
            store.record_source_run("nwps_forecast", "error", now_iso(), {"lid": lid, "error": str(exc)})
            continue
        try:
            issued, series = parse_forecast(forecast)
        except ValueError as exc:
            store.record_source_run("nwps_forecast", "fallback", fetched, {"lid": lid, "reason": str(exc)})
            continue
        store.save_forecast(region_id, gkey, issued, series)
        saved_fc += 1
        store.record_source_run("nwps_forecast", "ok", fetched, {
            "lid": lid, "issued": issued, "points": len(series)})
    return {"region": region_id, "observations": saved_obs,
            "forecasts": saved_fc, "fetched_at": fetched}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--from-file", default=None)
    args = ap.parse_args()
    print(run(args.region, args.from_file))
