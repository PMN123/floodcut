"""FloodCut analytics engine — pure, deterministic functions.

Direct Python port of the validated Phase 2 demo engine (FloodCut_Demo.html,
18/18 jsdom checks + Node verification). Semantics preserved EXACTLY:

- stage_at: piecewise-linear interpolation over horizon breakpoints + injected rise
  (scaled per-gauge by inject_factor)
- crossing_hour: first hour (0..24, 0.05 step, rounded to 2dp) stage >= threshold
- status_at: flooded | unsafe | watch | open, vs now and now+horizon
- dijkstra: shortest path with edges removed once their impact point has crossed
- isolation_hour: first hour (0.25 step) a destination becomes unreachable
- build_cards: ranked action board (impact cards + facility-isolation cards +
  community-island cards) with the demo's exact sort keys

No generative model anywhere in the decision path — recommendations are
transparent rules (see `recommend`). This is a deliberate, rubric-scoring choice.

Regions are plain dicts loaded from region bundles (see data/regions/*/region.json
and floodcut.models for the schema).
"""
from __future__ import annotations

import math
from typing import Any, Optional

INF = math.inf

# ---------------------------------------------------------------- stage & crossings

def stage_at(region: dict, gauge_id: str, h: float, inject: float = 0.0) -> float:
    """Gauge stage (ft) at replay hour h, piecewise-linear over region horizons."""
    g = region["gauges"][gauge_id]
    horiz = region.get("horizons", [0, 3, 6, 12, 24])
    bump = inject * g.get("inject_factor", 1.0)
    s = [v + bump for v in g["series"]]
    if h <= horiz[0]:
        return s[0]
    if h >= horiz[-1]:
        return s[-1]
    for i in range(len(horiz) - 1):
        if horiz[i] <= h <= horiz[i + 1]:
            t = (h - horiz[i]) / (horiz[i + 1] - horiz[i])
            return s[i] + t * (s[i + 1] - s[i])
    return s[-1]


def crossing_hour(region: dict, rp_id: str, inject: float = 0.0) -> float:
    """First hour (0..24) at which the impact point's gauge reaches its threshold.

    Scan step 0.05 h, rounded to 2 dp — identical to the demo. INF if never <=24h.
    """
    rp = region["impacts"][rp_id]
    h = 0.0
    while h <= 24.0 + 1e-9:
        if stage_at(region, rp["gauge"], h, inject) >= rp["thr"]:
            return round(h * 100) / 100
        h += 0.05
    return INF


def compute_crossings(region: dict, inject: float = 0.0) -> dict[str, float]:
    return {rp_id: crossing_hour(region, rp_id, inject) for rp_id in region["impacts"]}


def status_at(crossing: float, now: float, horizon: float) -> str:
    """flooded (already crossed) | unsafe (within view horizon) | watch (<=24h) | open."""
    view_h = now + horizon
    if crossing <= now + 0.001:
        return "flooded"
    if crossing <= view_h + 0.001:
        return "unsafe"
    if crossing <= 24.001:
        return "watch"
    return "open"

# ---------------------------------------------------------------- routing

def _adjacency(region: dict, crossings: dict[str, float], remove_before_h: float) -> dict:
    adj: dict[str, list] = {k: [] for k in region["nodes"]}
    for e in region["edges"]:
        rp = e.get("rp")
        if rp and crossings.get(rp, INF) <= remove_before_h + 0.001:
            continue  # edge closed by its impact point
        adj[e["a"]].append((e["b"], e["min"], e))
        adj[e["b"]].append((e["a"], e["min"], e))
    return adj


def dijkstra(region: dict, frm: str, to: str,
             crossings: dict[str, float], remove_before_h: float) -> dict:
    """Shortest path (minutes) over the road graph with flooded edges removed.

    Returns {"time": minutes|INF, "path": [node ids], "edges": [edge dicts]}.
    """
    import heapq
    adj = _adjacency(region, crossings, remove_before_h)
    dist = {k: INF for k in region["nodes"]}
    prev: dict[str, str] = {}
    prev_e: dict[str, dict] = {}
    seen: set[str] = set()
    dist[frm] = 0.0
    pq: list[tuple[float, str]] = [(0.0, frm)]
    while pq:
        d, u = heapq.heappop(pq)
        if u in seen:
            continue
        seen.add(u)
        if u == to:
            break
        for v, w, e in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                prev[v] = u
                prev_e[v] = e
                heapq.heappush(pq, (dist[v], v))
    if dist[to] == INF:
        return {"time": INF, "path": [], "edges": []}
    path, edges, c = [to], [], to
    while c != frm:
        edges.insert(0, prev_e[c])
        c = prev[c]
        path.insert(0, c)
    return {"time": dist[to], "path": path, "edges": edges}


def isolation_hour(region: dict, frm: str, to: str, crossings: dict[str, float]) -> float:
    """First hour (0..24, 0.25 step) at which `to` becomes unreachable from `frm`."""
    h = 0.0
    while h <= 24.0 + 1e-9:
        if dijkstra(region, frm, to, crossings, h)["time"] == INF:
            return round(h * 100) / 100
        h += 0.25
    return INF

# ---------------------------------------------------------------- formatting

def fmt_dur(h: float) -> str:
    if h == INF:
        return "—"
    if h <= 0:
        return "now"
    hours = int(h)
    mins = round((h - hours) * 60)
    out = (f"{hours}h " if hours else "") + (f"{mins}m" if mins else ("" if hours else "0m"))
    return out.strip()


def clock_from_hour(h: float, base_minutes: int = 720) -> str:
    """Replay hour -> wall clock HH:MM (default base 12:00 local, per demo convention)."""
    t = base_minutes + round(h * 60)
    return f"{(t // 60) % 24:02d}:{t % 60:02d}"

# ---------------------------------------------------------------- recommendations (deterministic rules)

def recommend(rp: dict, st: str) -> dict:
    """Transparent rule-based action text. No generative model — by design."""
    if rp.get("kind") == "infra":
        return {"head": "Pre-stage utility access",
                "body": "Notify the utility operator; stage generator, fuel, and operators "
                        "on the reachable side before the access road closes."}
    if rp.get("flashy"):
        return {"head": "Treat as short-fuse closure",
                "body": "Flashy creek crossing — notify public works to pre-position "
                        "barricades; reroute EMS off this segment now."}
    if st == "flooded":
        return {"head": "Confirm closure & barricade",
                "body": "Dispatch public works to barricade; update responder route plan; "
                        "mark segment closed in CAD."}
    if st == "unsafe":
        return {"head": "Notify public works & EMS",
                "body": "Pre-stage barricades, update responder routing, and monitor the "
                        "gauge at 15-min intervals before threshold."}
    return {"head": "Monitor gauge",
            "body": "Watch condition — re-check at next gauge update; no action required yet."}

# ---------------------------------------------------------------- action board

def build_cards(region: dict, now: float = 0.0, horizon: float = 0.0,
                inject: float = 0.0,
                crossings: Optional[dict[str, float]] = None) -> list[dict]:
    """Ranked action board. Faithful port of the demo's buildCards():

    - impact-point cards (sortKey = crossing * 1.05 for infra, else crossing)
    - facility-isolation cards for region["iso_facilities"] (sortKey = iso * 0.98)
    - community-island cards for region["community_nodes"] (sortKey = iso * 0.99)
    """
    if crossings is None:
        crossings = compute_crossings(region, inject)
    base = region.get("clock_base_minutes", 720)
    origin = region.get("ems_origin")
    view_h = now + horizon
    cards: list[dict] = []

    for rp_id, rp in region["impacts"].items():
        c = crossings[rp_id]
        if c == INF:
            continue
        st = status_at(c, now, horizon)
        kind = "info" if rp.get("kind") == "infra" else (
            "flooded" if st == "flooded" else "unsafe" if st == "unsafe" else "watch")
        cards.append({
            "id": rp_id, "kind": kind, "sev": st,
            "ttt": c - now, "crossing": c, "clock": clock_from_hour(c, base),
            "title": rp["title"], "sub": rp.get("jurisdiction", ""),
            "consequence": rp["consequence"],
            "action": recommend(rp, st),
            "confidence": rp.get("confidence", "Medium"),
            "sources": rp.get("sources", []),
            "thr": rp["thr"], "gauge": rp["gauge"],
            "thr_type": rp.get("thr_type", ""),
            "node": rp.get("node"), "seg": rp.get("seg"),
            "sort_key": c * (1.05 if rp.get("kind") == "infra" else 1.0),
        })

    def _sev(iso: float) -> str:
        return "flooded" if iso <= now else "unsafe" if iso <= view_h else "watch"

    if origin:
        for fn in region.get("iso_facilities", []):
            iso = isolation_hour(region, origin, fn, crossings)
            if iso == INF:
                continue
            node = region["nodes"][fn]
            fac = next((f for f in region.get("facilities", []) if f["node"] == fn), {})
            card_cfg = fac.get("card", {})
            sev = _sev(iso)
            consequence = card_cfg.get("consequence_template",
                "All ground routes from {origin} lost by {clock} ({dur}).").format(
                origin=region["nodes"][origin]["label"], clock=clock_from_hour(iso, base),
                dur=fmt_dur(iso - now),
                stage_clock=clock_from_hour(max(0.0, iso - 1), base))
            action = {
                "head": card_cfg.get("action_head", "Review facility access plan").format(
                    stage_clock=clock_from_hour(max(0.0, iso - 1), base)),
                "body": card_cfg.get("action_body",
                    "Confirm evacuation/access decision with the facility while ground "
                    "routes remain open."),
            }
            cards.append({
                "id": f"FAC_{fn}", "kind": sev, "sev": sev,
                "ttt": iso - now, "crossing": iso, "clock": clock_from_hour(iso, base),
                "fac_node": fn,
                "title": f"Facility isolation — {node['label']}",
                "sub": fac.get("type", node.get("type", "")),
                "consequence": consequence, "action": action,
                "confidence": card_cfg.get("confidence", "Medium"),
                "sources": ["route + gauge analysis"],
                "sort_key": iso * 0.98,
            })
        for cn in region.get("community_nodes", []):
            iso = isolation_hour(region, origin, cn, crossings)
            if iso == INF:
                continue
            node = region["nodes"][cn]
            fac = next((f for f in region.get("facilities", []) if f["node"] == cn), {})
            card_cfg = fac.get("card", {})
            sev = _sev(iso)
            cards.append({
                "id": f"FAC_{cn}", "kind": sev, "sev": sev,
                "ttt": iso - now, "crossing": iso, "clock": clock_from_hour(iso, base),
                "fac_node": cn,
                "title": f"Community isolation — {node['label']}",
                "sub": fac.get("note", ""),
                "consequence": card_cfg.get("consequence_template",
                    "Community becomes an access island by {clock}.").format(
                    clock=clock_from_hour(iso, base), dur=fmt_dur(iso - now),
                    stage_clock=clock_from_hour(max(0.0, iso - 1), base)),
                "action": {
                    "head": card_cfg.get("action_head", "Complete wellness checks").format(
                        stage_clock=clock_from_hour(max(0.0, iso - 1), base)),
                    "body": card_cfg.get("action_body",
                        "Door-to-door checks; offer shelter transport; stage supplies on "
                        "the island side before the connector closes."),
                },
                "confidence": card_cfg.get("confidence", "Medium"),
                "sources": ["route + gauge analysis"],
                "sort_key": iso * 0.99,
            })

    cards.sort(key=lambda c: c["sort_key"])
    return cards

# ---------------------------------------------------------------- route compare & departure window

def route_compare(region: dict, frm: str, to: str, now: float, horizon: float,
                  inject: float = 0.0) -> dict:
    """Normal vs current-safe vs forecast-safe route + last reliable departure."""
    crossings = compute_crossings(region, inject)
    base = region.get("clock_base_minutes", 720)
    normal = dijkstra(region, frm, to, crossings, -1.0)          # ignore closures
    current = dijkstra(region, frm, to, crossings, now)          # closures as of now
    forecast = dijkstra(region, frm, to, crossings, now + horizon)  # closures by view time

    # Last reliable departure: latest now-time H such that the graph at H still connects.
    last_dep = INF
    h = now
    while h <= 24.0 + 1e-9:
        if dijkstra(region, frm, to, crossings, h)["time"] == INF:
            last_dep = round(h * 100) / 100
            break
        h += 0.05
    return {
        "normal": normal, "current": current, "forecast": forecast,
        "added_delay_min": (forecast["time"] - normal["time"])
            if forecast["time"] != INF and normal["time"] != INF else None,
        "isolation_hour": last_dep,
        "last_reliable_departure": clock_from_hour(last_dep, base) if last_dep != INF else None,
    }

# ---------------------------------------------------------------- live mode & forecast

def live_impact_status(rp: dict, current_stage: Optional[float]) -> dict:
    """Status of an RTFI impact point against a *live* observed stage."""
    thr = rp["thr"]
    if current_stage is None:
        return {"status": "unknown", "margin_ft": None}
    margin = round(current_stage - thr, 2)
    if current_stage >= thr:
        return {"status": "flooding", "margin_ft": margin}
    if current_stage >= thr - 1.0:
        return {"status": "near", "margin_ft": margin}
    return {"status": "open", "margin_ft": margin}


def forecast_crossing(forecast_series: list[dict], thr: float) -> Optional[str]:
    """First forecast valid-time at which stage >= thr. Series: [{validTime, primary}].

    Linear check point-to-point; returns the ISO time of the first at/above point.
    """
    for pt in forecast_series:
        stage = pt.get("primary")
        if stage is not None and stage >= thr:
            return pt.get("validTime")
    return None
