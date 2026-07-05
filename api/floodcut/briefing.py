"""12-hour operational briefing — deterministic, generated from the action board.

No generative model: the briefing is assembled from the same cards the board
shows, with provenance. Formats: markdown (one-pager) and CSV (task list).
"""
from __future__ import annotations

import io
import math

from . import engine


def build_briefing(region: dict, now: float = 0.0, inject: float = 0.0) -> dict:
    base = region.get("clock_base_minutes", 720)
    crossings = engine.compute_crossings(region, inject)
    cards = engine.build_cards(region, now=now, horizon=12.0, inject=inject,
                               crossings=crossings)
    window = [c for c in cards if c["crossing"] <= now + 12.0 + 1e-9]
    later = [c for c in cards if c["crossing"] > now + 12.0 + 1e-9]
    return {
        "region": region["id"],
        "title": f"FloodCut 12-hour operational briefing — {region['name']}",
        "clock": engine.clock_from_hour(now, base),
        "integrity": region.get("integrity_banner", ""),
        "inject": inject,
        "window": window,
        "later": later,
    }


def to_markdown(b: dict) -> str:
    lines = [f"# {b['title']}",
             f"*Replay clock {b['clock']} · next 12 hours*",
             "" if not b["inject"] else f"**TEST-DATA INJECTION ACTIVE: +{b['inject']} ft**",
             f"> {b['integrity']}", ""]
    lines.append("## Act in this window")
    for c in b["window"]:
        t = "NOW" if c["ttt"] <= 0 else f"+{engine.fmt_dur(c['ttt'])} ({c['clock']})"
        lines += [f"### {t} — {c['title']}",
                  f"- **Status:** {c['sev'].upper()} · confidence {c['confidence']}",
                  f"- **Consequence:** {c['consequence']}",
                  f"- **Action:** {c['action']['head']}. {c['action']['body']}",
                  f"- **Evidence:** {', '.join(map(str, c.get('sources', [])))}"
                  + (f" · threshold {c.get('thr')} ft on gauge {c.get('gauge')}"
                     if c.get("thr") else ""), ""]
    if b["later"]:
        lines.append("## Beyond 12 hours (watch)")
        for c in b["later"]:
            lines.append(f"- {c['clock']} — {c['title']} ({c['sev']})")
    lines += ["", "---",
              "*Generated deterministically from the FloodCut action board. "
              "Every item traces to a gauge, threshold, and rule — no generative "
              "model in the decision path.*"]
    return "\n".join(lines)


def to_csv(b: dict) -> str:
    import csv
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["clock", "eta", "severity", "title", "action_head", "action_body",
                "confidence", "threshold_ft", "gauge"])
    for c in b["window"] + b["later"]:
        w.writerow([c["clock"], engine.fmt_dur(max(0.0, c["ttt"])), c["sev"],
                    c["title"], c["action"]["head"], c["action"]["body"],
                    c["confidence"], c.get("thr", ""), c.get("gauge", "")])
    return buf.getvalue()
