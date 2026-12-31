"""Load USGS Instantaneous Values, including the trimmed Erwin snapshot.

    python ingest/fetch_usgs.py --region erwin_tn
    python ingest/fetch_usgs.py --region erwin_tn --from-file data/raw/2026-07-04_usgs_iv_03465500.json
"""
from __future__ import annotations

import argparse

from common import get_payload, get_store, now_iso, stage_in_feet, timestamp

IV_URL = ("https://waterservices.usgs.gov/nwis/iv/?format=json&sites={site}"
          "&parameterCd=00065,62615&siteStatus=all")


def parse_iv(payload: dict) -> list[dict]:
    """Normalize WaterML JSON or one trimmed gauge reading from the archive."""
    if not isinstance(payload, dict):
        return []
    if "siteCode" in payload:
        # The bundled July 4 response kept one June 5 reading, not a WaterML envelope.
        site, variable = payload["siteCode"], payload.get("variable", "")
        if "height, ft" not in variable.lower():
            return []
        series = [{"sourceInfo": {"siteCode": [{"value": site}]},
                   "variable": {"variableName": variable},
                   "values": [{"value": [payload]}]}]
    else:
        body = payload.get("value")
        series = body.get("timeSeries") if isinstance(body, dict) else None

    readings = []
    for ts in series or []:
        sites = (ts.get("sourceInfo") or {}).get("siteCode")
        if not sites or not sites[0].get("value"):
            continue
        variable = ts.get("variable") or {}
        unit = (variable.get("unit") or {}).get("unitCode")
        sentinel = stage_in_feet(variable.get("noDataValue"))
        for block in ts.get("values") or []:
            for sample in block.get("value") or []:
                value = stage_in_feet(sample.get("value"), unit)
                if value is None or value == sentinel or timestamp(sample.get("dateTime")) is None:
                    continue
                readings.append({"site": sites[0]["value"], "value": value,
                                 "ts": sample["dateTime"], "variable": variable.get("variableName"),
                                 "qualifiers": sample.get("qualifiers", [])})
    return readings


def run(region_id: str, from_file: str | None = None) -> dict:
    store = get_store()
    region = store.get_region(region_id)
    if not region:
        raise SystemExit(f"unknown region {region_id}")
    fetched, saved = now_iso(), 0
    for gkey, gauge in region["gauges"].items():
        site = gauge.get("usgs_site")
        if not site:
            continue
        try:
            payload, fetched = get_payload(
                IV_URL.format(site=site), "usgs_iv", f"usgs_iv_{site}", from_file, store)
        except Exception as exc:
            store.record_source_run("usgs_iv", "error", now_iso(), {"site": site, "error": str(exc)})
            continue
        readings = [row for row in parse_iv(payload) if row["site"] == site]
        if not readings:
            store.record_source_run("usgs_iv", "fallback", fetched, {
                "site": site, "reason": "No usable IV observations for this gauge"})
            continue
        latest = max(readings, key=lambda reading: timestamp(reading["ts"]))
        store.save_observation(region_id, gkey, latest["value"], latest["ts"], "usgs_iv")
        store.record_source_run("usgs_iv", "ok", fetched, {
            "site": site, "value": latest["value"], "ts": latest["ts"]})
        saved += 1
    return {"region": region_id, "gauges_saved": saved, "fetched_at": fetched}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--from-file", default=None)
    args = ap.parse_args()
    print(run(args.region, args.from_file))
