"""Read-only API for the modeled replay, recorded comparisons and local feeds."""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from . import __version__, engine
from .briefing import build_briefing, to_csv, to_markdown
from .measurements import load_snapshot, nwps_observation, stage_in_feet, timestamp
from .store import get_store

app = FastAPI(title="FloodCut API", version=__version__,
              description="Modeled access loss and gauge threshold comparisons. "
                          "For demonstration only. No verified road closures or safe routes.")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]+)?",
    allow_methods=["GET"],
)

ReplayHour = Annotated[float, Query(ge=0, le=engine.REPLAY_HOURS, allow_inf_nan=False)]
Rise = Annotated[float, Query(ge=0, allow_inf_nan=False)]


def _region_or_404(region_id: str) -> dict:
    region = get_store().get_region(region_id)
    if not region:
        raise HTTPException(404, f"unknown region: {region_id}")
    return region


def _require_replay(region: dict, now: float, horizon: float = 0) -> None:
    if region["mode"] != "replay":
        raise HTTPException(400, "Only available for modeled replay regions")
    if now + horizon > engine.REPLAY_HOURS:
        raise HTTPException(422, "View extends beyond the 24-hour replay")


def _staleness(fetched_at: str | None, stale_minutes: float = 120,
               now: datetime | None = None) -> str:
    if not fetched_at:
        return "never"
    dt = timestamp(fetched_at)
    if dt is None:
        return "unknown"
    mins = ((now or datetime.now(timezone.utc)) - dt).total_seconds() / 60
    if mins < -5:
        return "unknown"
    return "fresh" if mins <= 30 else "aging" if mins <= stale_minutes else "stale"


def _region_source_runs(region: dict) -> list[dict]:
    """Latest run per applicable worker/gauge; global RTFI applies to every region."""
    sites = {str(g["usgs_site"]) for g in region.get("gauges", {}).values() if g.get("usgs_site")}
    lids = {str(g["nws_lid"]).upper() for g in region.get("gauges", {}).values() if g.get("nws_lid")}
    latest = {}
    for run in get_store().source_runs(1000):
        detail = run.get("detail") or {}
        target_region = detail.get("region_id", detail.get("region"))
        lid, site = str(detail.get("lid", "")).upper(), str(detail.get("site", ""))
        applies = (run["source"] == "rtfi" or
                   (target_region == region["id"] if target_region else lid in lids or site in sites))
        if applies:
            key = (run["source"], target_region or lid or site)
            latest.setdefault(key, {**run, "staleness": _staleness(run["fetched_at"])})
    return list(latest.values())


def _clean(x):
    """JSON-safe: Infinity -> None (isolation 'not within 24h')."""
    if isinstance(x, float) and not math.isfinite(x):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    return x


@app.get("/health")
def health():
    get_store()  # The demo isn't ready until both bundles have loaded.
    return {"ok": True, "service": "floodcut-api"}


@app.get("/regions")
def regions():
    return get_store().list_regions()


@app.get("/regions/{region_id}")
def region_detail(region_id: str):
    region = _region_or_404(region_id)
    store = get_store()
    return _clean({**region,
                   "observations": _observations(store, region_id),
                   "freshness": _region_source_runs(region)})


@app.get("/regions/{region_id}/timeline")
def timeline(region_id: str, now: ReplayHour = 0.0, inject: Rise = 0.0):
    region = _region_or_404(region_id)
    _require_replay(region, now)
    base = region.get("clock_base_minutes", 720)
    horizons = region.get("horizons", [0, 3, 6, 12, 24])
    return {"horizons": [
        {"h": h, "label": "Now" if h == 0 else f"+{h}h",
         "clock": engine.clock_from_hour(now + h, base),
         "stages": {g: round(engine.stage_at(region, g, now + h, inject), 2)
                    for g in region["gauges"]}}
        for h in horizons if now + h <= engine.REPLAY_HOURS]}


@app.get("/regions/{region_id}/actions")
def actions(region_id: str, now: ReplayHour = 0.0, horizon: ReplayHour = 0.0,
            inject: Rise = 0.0):
    region = _region_or_404(region_id)
    if region["mode"] == "live":
        if now or horizon or inject:
            raise HTTPException(400, "Live comparisons do not accept replay controls")
        return live_status(region_id)
    _require_replay(region, now, horizon)
    cards = engine.build_cards(region, now=now, horizon=horizon, inject=inject)
    urgent = sum(1 for c in cards if c["sev"] in ("flooded", "unsafe"))
    return _clean({"mode": "replay", "integrity": region.get("integrity_banner"),
                   "now": now, "horizon": horizon, "inject": inject,
                   "count": len(cards), "urgent": urgent, "cards": cards})


# Allowlisted snapshots keep arbitrary file paths out of the HTTP interface.
_RECORDED = {
    ("monroe_in", "2026-07-14"): ("2026-07-14_nwps_moni3_2058.json", "moni"),
}


def _observations(store, region_id: str) -> dict:
    observations = store.latest_observations(region_id)
    for reading in observations.values():
        reading["value"] = stage_in_feet(reading["value"])
        if reading["source"] == "rtfi_fallback":
            # RTFI provides the retrieval time only. It cannot establish freshness.
            reading["fallback_retrieved_at"] = reading["ts"]
            reading["ts"] = None
    return observations


def _recorded_observations(region: dict, snapshot: str) -> tuple[dict, str]:
    entry = _RECORDED.get((region["id"], snapshot))
    if not entry:
        raise HTTPException(404, f"No recorded snapshot {snapshot} for {region['id']}")
    filename, key = entry
    path = Path(__file__).resolve().parents[2] / "data" / "raw" / filename
    try:
        payload, fetched = load_snapshot(path)
        value, observed = nwps_observation(payload, region["gauges"][key]["nws_lid"])
        if fetched[:10] != snapshot or timestamp(observed) > timestamp(fetched):
            raise ValueError("Observation outside recorded window")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(503, "Recorded gauge file is unavailable or invalid") from exc
    return {key: {"value": value, "ts": observed,
                  "source": f"nwps_observed (recorded {fetched})"}}, fetched


def _forecast_window(forecast: dict | None, reference: datetime) -> tuple[str, list[dict]]:
    """Check issue time once per gauge. Discard invalid or expired predictions."""
    if not forecast:
        return "never", []
    freshness = _staleness(forecast.get("issued"), stale_minutes=1440, now=reference)
    if freshness not in ("fresh", "aging"):
        return freshness, []
    points = []
    for point in forecast.get("series") or []:
        if not isinstance(point, dict):
            continue
        valid = timestamp(point.get("validTime"))
        stage = stage_in_feet(point.get("primary"), point.get("primaryUnit"))
        if valid and valid >= reference and stage is not None:
            points.append({"validTime": point["validTime"], "primary": stage})
    points.sort(key=lambda point: timestamp(point["validTime"]))
    return freshness, points


@app.get("/regions/{region_id}/live")
def live_status(region_id: str, snapshot: str | None = None):
    """Compare reference elevations to a saved reading or locally ingested data."""
    region = _region_or_404(region_id)
    if region["mode"] != "live":
        raise HTTPException(400, "Modeled impact points cannot be used for live comparisons")
    if snapshot is not None:
        obs, retrieved = _recorded_observations(region, snapshot)
        reference = timestamp(retrieved)
        forecasts = {key: None for key in region["gauges"]}
        runs = []
        integrity = (f"RECORDED ({snapshot}). Observation age is measured at retrieval. "
                     "Threshold comparisons do not verify road closures.")
    else:
        store = get_store()
        obs = _observations(store, region_id)
        forecasts = {key: store.latest_forecast(region_id, key) for key in region["gauges"]}
        reference = datetime.now(timezone.utc)
        retrieved = None
        runs = _region_source_runs(region)
        integrity = region.get("integrity_banner")
    windows = {key: _forecast_window(fc, reference) for key, fc in forecasts.items()}
    cards = []
    for rp_id, rp in region["impacts"].items():
        gauge = rp["gauge"]
        reading = obs.get(gauge, {})
        st = engine.live_impact_status(rp, reading.get("value"))
        if reading.get("source") == "rtfi_fallback" or (reading and reading.get("value") is None):
            observed_staleness = "unknown"
        else:
            observed_staleness = _staleness(reading.get("ts"), now=reference)
        current = st["status"] if observed_staleness in ("fresh", "aging") else "unknown"
        fc = forecasts[gauge]
        forecast_staleness, future_points = windows[gauge]
        crossing = engine.forecast_crossing(future_points, rp["thr"]) if current != "flooding" else None
        sources = rp.get("sources", [])
        if reading.get("source") == "usgs_iv" and "usgs" in region.get("sources", {}):
            sources = ["usgs" if source == gauge else source for source in sources]
        elif reading.get("source") == "rtfi_fallback" and not future_points:
            sources = ["rtfi"]
        cards.append({
            "id": rp_id, "title": re.sub(r"\s+(closed|flooded)\.?$", "", rp["title"], flags=re.IGNORECASE),
            "impact_statement": rp["title"], "sub": rp.get("jurisdiction", ""),
            "consequence": f"Potential impact at {rp['thr']} ft: {rp['consequence']}", "kind": rp.get("kind"),
            "status": current, "last_observed_status": st["status"],
            "observation_staleness": observed_staleness, "margin_ft": st["margin_ft"],
            "thr": rp["thr"], "gauge": gauge,
            "observed": reading.get("value"), "observed_ts": reading.get("ts"),
            "observed_source": reading.get("source"),
            "fallback_retrieved_at": reading.get("fallback_retrieved_at"),
            "forecast_crossing": crossing, "forecast_staleness": forecast_staleness,
            "forecast_issued": fc.get("issued") if fc else None,
            "forecast": {"issued": fc.get("issued"), "series": future_points} if fc else None,
            "forecast_usable": bool(future_points),
            "forecast_limitation": None if future_points else "No unexpired forecast with future coverage",
            "confidence": rp.get("confidence", "Medium") if observed_staleness == "fresh" else "Low",
            "sources": sources,
            "lat": rp.get("lat"), "lon": rp.get("lon"),
            "thr_type": rp.get("thr_type", ""),
        })
    order = {"flooding": 0, "near": 1, "open": 3, "unknown": 4}

    def priority(card):
        crossing = timestamp(card["forecast_crossing"])
        rank = order[card["status"]]
        margin = card["margin_ft"]
        return (min(rank, 2) if crossing else rank,
                crossing.timestamp() if crossing else math.inf,
                -margin if margin is not None else math.inf)

    cards.sort(key=priority)
    return _clean({"mode": "recorded" if snapshot else "live", "snapshot": snapshot,
                   "snapshot_retrieved": retrieved, "integrity": integrity,
                   "observations": obs, "forecasts": forecasts,
                   "freshness": runs, "count": len(cards),
                   "flooding": sum(1 for c in cards if c["status"] == "flooding"),
                   "cards": cards})


@app.get("/regions/{region_id}/routes")
def routes(region_id: str, frm: str = Query(..., alias="from"), to: str = Query(...),
           now: ReplayHour = 0.0, horizon: ReplayHour = 0.0, inject: Rise = 0.0):
    region = _region_or_404(region_id)
    _require_replay(region, now, horizon)
    if frm not in region["nodes"] or to not in region["nodes"]:
        raise HTTPException(400, "unknown node")
    return _clean(engine.route_compare(region, frm, to, now, horizon, inject))


@app.get("/regions/{region_id}/facilities")
def facilities(region_id: str, now: ReplayHour = 0.0, horizon: ReplayHour = 0.0,
               inject: Rise = 0.0):
    region = _region_or_404(region_id)
    _require_replay(region, now, horizon)
    crossings = engine.compute_crossings(region, inject)
    origin = region.get("ems_origin")
    base = region.get("clock_base_minutes", 720)
    out = []
    for f in region.get("facilities", []):
        row = {**{k: v for k, v in f.items() if k != "card"}}
        if origin:
            iso = engine.isolation_hour(region, origin, f["node"], crossings)
            r = engine.dijkstra(region, origin, f["node"], crossings, now + horizon)
            row.update({
                "isolation_hour": iso,
                "isolation_clock": engine.clock_from_hour(iso, base)
                    if iso != math.inf else "stable ≥24h",
                "reachable_at_view": r["time"] != math.inf,
                "route_min_at_view": r["time"] if r["time"] != math.inf else None,
            })
        out.append(row)
    return _clean({"facilities": out})


@app.get("/regions/{region_id}/sources")
def sources(region_id: str):
    region = _region_or_404(region_id)
    return {"registry": region.get("sources", {}),
            "runs": _region_source_runs(region),
            "integrity": region.get("integrity_banner")}


@app.get("/regions/{region_id}/briefing")
def briefing(region_id: str, now: ReplayHour = 0.0, inject: Rise = 0.0,
             format: Literal["json", "md", "csv"] = "json"):
    region = _region_or_404(region_id)
    _require_replay(region, now, 12)
    b = build_briefing(region, now=now, inject=inject)
    if format == "md":
        return Response(to_markdown(b), media_type="text/markdown")
    if format == "csv":
        return Response(to_csv(b), media_type="text/csv")
    return _clean(b)
