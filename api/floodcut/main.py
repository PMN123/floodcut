"""FloodCut API — FastAPI app.

Stateless by design: replay state (now / horizon / inject) travels as query
parameters, so the API is cacheable, reproducible, and trivially demoable.
Live regions additionally serve real observations/forecasts recorded by the
ingestion workers, with per-source freshness.

Run:  uvicorn floodcut.main:app --reload
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from . import engine
from .briefing import build_briefing, to_csv, to_markdown
from .store import get_store

app = FastAPI(title="FloodCut API", version="0.3.0",
              description="Timed access-loss forecast + ranked action board. "
                          "IEEE Response Quest Challenge 2026 — Phase 3.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


def _region_or_404(region_id: str) -> dict:
    region = get_store().get_region(region_id)
    if not region:
        raise HTTPException(404, f"unknown region: {region_id}")
    return region


def _staleness(fetched_at: str | None) -> str:
    if not fetched_at:
        return "never"
    try:
        dt = datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
        mins = (datetime.now(timezone.utc) - dt).total_seconds() / 60
    except ValueError:
        return "unknown"
    return "fresh" if mins <= 30 else "aging" if mins <= 120 else "stale"


def _clean(x):
    """JSON-safe: Infinity -> None (isolation 'not within 24h')."""
    if isinstance(x, float) and math.isinf(x):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    return x


@app.get("/health")
def health():
    return {"ok": True, "service": "floodcut-api"}


@app.get("/regions")
def regions():
    return get_store().list_regions()


@app.get("/regions/{region_id}")
def region_detail(region_id: str):
    region = _region_or_404(region_id)
    store = get_store()
    return _clean({**region,
                   "observations": store.latest_observations(region_id),
                   "freshness": [
                       {**r, "staleness": _staleness(r["fetched_at"])}
                       for r in store.source_runs(20)]})


@app.get("/regions/{region_id}/timeline")
def timeline(region_id: str, now: float = 0.0, inject: float = 0.0):
    region = _region_or_404(region_id)
    base = region.get("clock_base_minutes", 720)
    horizons = region.get("horizons", [0, 3, 6, 12, 24])
    return {"horizons": [
        {"h": h, "label": "Now" if h == 0 else f"+{h}h",
         "clock": engine.clock_from_hour(now + h, base),
         "stages": {g: round(engine.stage_at(region, g, now + h, inject), 2)
                    for g in region["gauges"]}}
        for h in horizons]}


@app.get("/regions/{region_id}/actions")
def actions(region_id: str, now: float = 0.0, horizon: float = 0.0,
            inject: float = 0.0):
    region = _region_or_404(region_id)
    if region["mode"] == "live":
        return live_status(region_id)
    cards = engine.build_cards(region, now=now, horizon=horizon, inject=inject)
    urgent = sum(1 for c in cards if c["sev"] in ("flooded", "unsafe"))
    return _clean({"mode": "replay", "integrity": region.get("integrity_banner"),
                   "now": now, "horizon": horizon, "inject": inject,
                   "count": len(cards), "urgent": urgent, "cards": cards})


@app.get("/regions/{region_id}/live")
def live_status(region_id: str):
    region = _region_or_404(region_id)
    store = get_store()
    obs = store.latest_observations(region_id)
    cards = []
    for rp_id, rp in region["impacts"].items():
        g = obs.get(rp["gauge"], {})
        st = engine.live_impact_status(rp, g.get("value"))
        fc = store.latest_forecast(region_id, rp["gauge"])
        fc_cross = (engine.forecast_crossing(fc["series"], rp["thr"])
                    if fc and st["status"] != "flooding" else None)
        cards.append({
            "id": rp_id, "title": rp["title"], "sub": rp.get("jurisdiction", ""),
            "consequence": rp["consequence"], "kind": rp.get("kind"),
            "status": st["status"], "margin_ft": st["margin_ft"],
            "thr": rp["thr"], "gauge": rp["gauge"],
            "observed": g.get("value"), "observed_ts": g.get("ts"),
            "observed_source": g.get("source"),
            "forecast_crossing": fc_cross,
            "confidence": rp.get("confidence", "Medium"),
            "sources": rp.get("sources", []),
            "lat": rp.get("lat"), "lon": rp.get("lon"),
            "thr_type": rp.get("thr_type", ""),
        })
    order = {"flooding": 0, "near": 1, "open": 2, "unknown": 3}
    cards.sort(key=lambda c: (order[c["status"]],
                              -(c["margin_ft"] if c["margin_ft"] is not None else -999)))
    return _clean({"mode": "live", "integrity": region.get("integrity_banner"),
                   "observations": obs,
                   "freshness": [{**r, "staleness": _staleness(r["fetched_at"])}
                                 for r in store.source_runs(10)],
                   "count": len(cards),
                   "flooding": sum(1 for c in cards if c["status"] == "flooding"),
                   "cards": cards})


@app.get("/regions/{region_id}/routes")
def routes(region_id: str, frm: str = Query(..., alias="from"), to: str = ...,
           now: float = 0.0, horizon: float = 0.0, inject: float = 0.0):
    region = _region_or_404(region_id)
    if frm not in region["nodes"] or to not in region["nodes"]:
        raise HTTPException(400, "unknown node")
    return _clean(engine.route_compare(region, frm, to, now, horizon, inject))


@app.get("/regions/{region_id}/facilities")
def facilities(region_id: str, now: float = 0.0, horizon: float = 0.0,
               inject: float = 0.0):
    region = _region_or_404(region_id)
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
    runs = get_store().source_runs(50)
    latest_by_source: dict[str, dict] = {}
    for r in runs:
        latest_by_source.setdefault(r["source"], r)
    return {"registry": region.get("sources", {}),
            "runs": [{**r, "staleness": _staleness(r["fetched_at"])}
                     for r in latest_by_source.values()],
            "integrity": region.get("integrity_banner")}


@app.get("/regions/{region_id}/briefing")
def briefing(region_id: str, now: float = 0.0, inject: float = 0.0,
             format: str = "json"):
    region = _region_or_404(region_id)
    b = build_briefing(region, now=now, inject=inject)
    if format == "md":
        return Response(to_markdown(b), media_type="text/markdown")
    if format == "csv":
        return Response(to_csv(b), media_type="text/csv")
    return _clean(b)
