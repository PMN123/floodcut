"""Export a modeled 12-hour window from the same cards shown on the board."""
from __future__ import annotations

import csv
import io

from . import engine


def build_briefing(region: dict, now: float = 0.0, inject: float = 0.0) -> dict:
    base = region.get("clock_base_minutes", 720)
    crossings = engine.compute_crossings(region, inject)
    cards = engine.build_cards(region, now=now, horizon=12.0, inject=inject,
                               crossings=crossings)
    return {
        "region": region["id"],
        "title": f"FloodCut 12-hour replay briefing · {region['name']}",
        "clock": engine.clock_from_hour(now, base),
        "integrity": region.get("integrity_banner", ""),
        "inject": inject,
        "earlier": [c for c in cards if c["ttt"] < 0],
        "window": [c for c in cards if 0 <= c["ttt"] <= 12],
        "later": [c for c in cards if c["ttt"] > 12],
    }


def to_markdown(b: dict) -> str:
    lines = [f"# {b['title']}",
             f"*Replay clock {b['clock']} · next 12 hours*",
             "" if not b["inject"] else f"**Test rise +{b['inject']:g} ft**",
             f"> {b['integrity']}", "",
             "Road closures use three-minute samples. Facility and community checks "
             "run every 15 minutes. These times describe the model only.", ""]
    lines.append("## Next 12 hours")
    if not b["window"]:
        lines.append("No new crossings in this window.")
    for c in b["window"]:
        t = "NOW" if c["ttt"] <= 0 else f"+{engine.fmt_dur(c['ttt'])} ({c['clock']})"
        lines += [f"### {t} · {c['title']}",
                  f"- {c['consequence']}",
                  f"- **{c['action']['head']}**. {c['action']['body']}",
                  f"- Scenario inputs · {', '.join(map(str, c.get('sources', [])))}"
                  + (f" · {c['thr']} ft at {c['gauge']}" if "thr" in c else ""), ""]
    if b["later"]:
        lines.append("## Beyond 12 hours")
        for c in b["later"]:
            lines.append(f"- {c['clock']} · {c['title']}")
    if b["earlier"]:
        lines.append("## Already crossed")
        for c in b["earlier"]:
            lines.append(f"- {c['clock']} · {c['title']}")
    lines += ["", "---", "*Replay only. These results cannot establish actual road conditions.*"]
    return "\n".join(lines)


def to_csv(b: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["region", "mode", "replay_clock", "inject_ft",
                "clock", "eta", "severity", "title", "action_head", "action_body",
                "confidence", "threshold_ft", "gauge"])
    for c in b["window"] + b["later"] + b["earlier"]:
        w.writerow([b["region"], "modeled replay", b["clock"], b["inject"],
                    c["clock"], "earlier" if c["ttt"] < 0 else engine.fmt_dur(c["ttt"]), c["sev"],
                    c["title"], c["action"]["head"], c["action"]["body"],
                    c["confidence"], c.get("thr", ""), c.get("gauge", "")])
    return buf.getvalue()
