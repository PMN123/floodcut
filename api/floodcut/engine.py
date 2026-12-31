"""Deterministic replay of an undirected road graph.

The hydrograph is interpolated between the supplied readings. Once an
impact threshold is reached, its links stay closed for the rest of the
scenario. Route loss uses a three-minute grid. The facility board checks
on the quarter-hour, so it can report the same disconnection later.
"""
from __future__ import annotations

import heapq
import math
from typing import Optional

INF = math.inf
REPLAY_HOURS = 24
SAMPLES_PER_HOUR = 20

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

    Use integer ticks so a crossing exactly on a grid boundary isn't delayed
    by accumulated floating-point error. INF means no crossing in the replay.
    """
    rp = region["impacts"][rp_id]
    for tick in range(REPLAY_HOURS * SAMPLES_PER_HOUR + 1):
        h = tick / SAMPLES_PER_HOUR
        if stage_at(region, rp["gauge"], h, inject) >= rp["thr"]:
            return h
    return INF


def compute_crossings(region: dict, inject: float = 0.0) -> dict[str, float]:
    return {rp_id: crossing_hour(region, rp_id, inject) for rp_id in region["impacts"]}


def status_at(crossing: float, now: float, horizon: float) -> str:
    """flooded (already crossed) | unsafe (within view horizon) | watch (<=24h) | open."""
    view_h = now + horizon
    if crossing <= now + 1e-9:
        return "flooded"
    if crossing <= view_h + 1e-9:
        return "unsafe"
    if crossing <= REPLAY_HOURS:
        return "watch"
    return "open"

# ---------------------------------------------------------------- routing

def _adjacency(region: dict, crossings: dict[str, float], remove_before_h: float) -> dict:
    adj: dict[str, list] = {k: [] for k in region["nodes"]}
    for e in region["edges"]:
        rp = e.get("rp")
        if rp and crossings.get(rp, INF) <= remove_before_h + 1e-9:
            continue  # edge closed by its impact point
        adj[e["a"]].append((e["b"], e["min"], e))
        adj[e["b"]].append((e["a"], e["min"], e))
    return adj


def dijkstra(region: dict, frm: str, to: str,
             crossings: dict[str, float], remove_before_h: float) -> dict:
    """Shortest path (minutes) over the road graph with flooded edges removed.

    Returns {"time": minutes|INF, "path": [node ids], "edges": [edge dicts]}.
    """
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
        edges.append(prev_e[c])
        c = prev[c]
        path.append(c)
    return {"time": dist[to], "path": path[::-1], "edges": edges[::-1]}


def access_loss_hour(region: dict, frm: str, to: str, crossings: dict[str, float]) -> float:
    """First disconnection in the replay, independent of the viewer's clock.

    Reachability only changes when an edge closes. Check the initial state
    and each distinct closure, even when several roads share one threshold.
    """
    events = {0.0}
    for edge in region["edges"]:
        hour = crossings.get(edge.get("rp"), INF)
        if 0 < hour <= REPLAY_HOURS:
            events.add(hour)
    for hour in sorted(events):
        if dijkstra(region, frm, to, crossings, hour)["time"] == INF:
            return hour
    return INF


def isolation_hour(region: dict, frm: str, to: str, crossings: dict[str, float]) -> float:
    """First quarter-hour board check that observes disconnection."""
    lost = access_loss_hour(region, frm, to, crossings)
    return math.ceil(lost * 4) / 4 if lost != INF else INF

# ---------------------------------------------------------------- formatting

def fmt_dur(h: float) -> str:
    if h == INF:
        return "—"
    if h <= 0:
        return "now"
    hours, mins = divmod(round(h * 60), 60)
    out = (f"{hours}h " if hours else "") + (f"{mins}m" if mins else ("" if hours else "0m"))
    return out.strip()


def clock_from_hour(h: float, base_minutes: int = 720) -> str:
    """Replay hour -> wall clock HH:MM (default base 12:00 local, per demo convention)."""
    t = base_minutes + round(h * 60)
    return f"{(t // 60) % 24:02d}:{t % 60:02d}"

# ---------------------------------------------------------------- recommendations (deterministic rules)

def recommend(rp: dict, st: str, *, gates_link: bool = True) -> dict:
    """Suggest a model check for each threshold, never a dispatch decision."""
    if not gates_link:
        return {"head": "Compare the gauge and threshold",
                "body": "The marker changes color when the modeled water level reaches the threshold."}
    if rp.get("kind") == "infra":
        return {"head": "Check the facility link",
                "body": "The modeled road serves a utility. Its closure says nothing about power or water service."}
    if rp.get("flashy"):
        return {"head": "Compare the two gauges",
                "body": "This crossing follows the tributary hydrograph. Compare its timing with the main river."}
    if st == "flooded":
        return {"head": "Trace the detour",
                "body": "The replay has removed this link. Compare the current path with the baseline."}
    if st == "unsafe":
        return {"head": "Compare routes",
                "body": "This link drops out within the selected horizon. Check which destinations lose access."}
    return {"head": "Inspect the threshold",
            "body": "Move the timeline to the crossing time to see which paths change."}


def _isolation_card(region: dict, dest: str, hour: float, now: float,
                    horizon: float, community: bool) -> dict:
    """Both kinds of access alert share the board's quarter-hour sampling."""
    node = region["nodes"][dest]
    facility = next((f for f in region.get("facilities", []) if f["node"] == dest), {})
    cfg = facility.get("card", {})
    base = region.get("clock_base_minutes", 720)
    clock = clock_from_hour(hour, base)
    labels = {
        "origin": region["nodes"][region["ems_origin"]]["label"],
        "clock": clock,
        "dur": fmt_dur(hour - now),
        "stage_clock": clock_from_hour(max(0, hour - 1), base),
    }
    status = status_at(hour, now, horizon)
    kind = "Community" if community else "Facility"
    default = "The {clock} model check finds no path from {origin}."
    return {
        "id": f"FAC_{dest}", "kind": status, "sev": status,
        "ttt": hour - now, "crossing": hour, "clock": clock, "fac_node": dest,
        "title": f"{kind} isolation — {node['label']}",
        "sub": facility.get("note", "") if community else facility.get("type", node.get("type", "")),
        "consequence": cfg.get("consequence_template", default).format(**labels),
        "action": {
            "head": cfg.get("action_head", "Review the final connection").format(**labels),
            "body": cfg.get("action_body", "Compare paths before and after the modeled closure."),
        },
        "confidence": cfg.get("confidence", "Medium"),
        "sources": ["Modeled road graph and gauge series"],
        "sort_key": hour * (0.99 if community else 0.98),
    }


# ---------------------------------------------------------------- action board

def build_cards(region: dict, now: float = 0.0, horizon: float = 0.0,
                inject: float = 0.0,
                crossings: Optional[dict[str, float]] = None) -> list[dict]:
    """Ranked action board using the scenario's priority weights:

    - impact-point cards (sortKey = crossing * 1.05 for infra, else crossing)
    - facility-isolation cards for region["iso_facilities"] (sortKey = iso * 0.98)
    - community-island cards for region["community_nodes"] (sortKey = iso * 0.99)
    """
    if crossings is None:
        crossings = compute_crossings(region, inject)
    base = region.get("clock_base_minutes", 720)
    origin = region.get("ems_origin")
    cards: list[dict] = []

    gates = {edge.get("rp") for edge in region["edges"]}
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
            "action": recommend(rp, st, gates_link=rp_id in gates),
            "confidence": rp.get("confidence", "Medium"),
            "sources": rp.get("sources", []),
            "thr": rp["thr"], "gauge": rp["gauge"],
            "thr_type": rp.get("thr_type", ""),
            "node": rp.get("node"), "seg": rp.get("seg"),
            "sort_key": c * (1.05 if rp.get("kind") == "infra" else 1.0),
        })

    if origin:
        for key in ("iso_facilities", "community_nodes"):
            for dest in region.get(key, []):
                hour = isolation_hour(region, origin, dest, crossings)
                if hour != INF:
                    cards.append(_isolation_card(region, dest, hour, now, horizon,
                                                  community=key == "community_nodes"))

    cards.sort(key=lambda c: c["sort_key"])
    return cards


# ---------------------------------------------------------------- route comparison

def route_compare(region: dict, frm: str, to: str, now: float, horizon: float,
                  inject: float = 0.0) -> dict:
    """Compare paths through the baseline, current and projected road graphs."""
    crossings = compute_crossings(region, inject)
    base = region.get("clock_base_minutes", 720)
    normal = dijkstra(region, frm, to, crossings, -1.0)          # ignore closures
    current = dijkstra(region, frm, to, crossings, now)          # closures as of now
    forecast = dijkstra(region, frm, to, crossings, now + horizon)  # closures by view time

    lost = access_loss_hour(region, frm, to, crossings)
    return {
        "normal": normal, "current": current, "forecast": forecast,
        "added_delay_min": (forecast["time"] - normal["time"])
            if forecast["time"] != INF and normal["time"] != INF else None,
        "isolation_hour": lost,
        "access_loss_time": clock_from_hour(lost, base) if lost != INF else None,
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
