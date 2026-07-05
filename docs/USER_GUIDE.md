# FloodCut user guide (responder-facing)

**What it answers:** which roads, bridges, facilities, and communities lose access
next — when — and what to do before the window closes.

## 60 seconds to the top 3 risks

1. Open FloodCut → the **Action Board** is already ranked by time-to-impact.
2. The top cards are the next failures. Each card answers the same six things in the
   same order: **what · where · when · consequence · action · evidence.**
3. Click a card → the map highlights it; the **Evidence Drawer** shows the gauge,
   threshold, confidence, provenance, and limitations behind the recommendation.

## The timeline (replay regions)

Now / +3h / +6h / +12h / +24h buttons re-rank the board and recolor the map for that
view time. In the Helene replay: at **+6h** the hospital is down to one fragile route;
at **+12h** it has **no ground route** — the board told you at Now to begin ground
evacuation before ~19:00.

## Route Mode

Pick a destination facility: compare **normal** vs **current-safe** vs
**forecast-safe** routes, the added delay, and the **last reliable departure** time —
the single most actionable number in the product.

## Facilities

Isolation time, reachability at the current view, route minutes, and aggregate
vulnerability context for every tracked facility. Shelter and transfer destinations
stay visibly stable.

## Live region (Monroe Lake, IN)

Real RTFI reference points vs the live pool elevation, with margins in feet, real
observation timestamps, source labels, and NWS forecast crossings when issued.
Updates automatically every minute in the UI; ingestion refreshes every 15 minutes.

## Replay & test injection

▶ Replay advances the clock deterministically. **Inject +3 ft** raises the whole
curve (tributary partially) — watch River Rd flip to FLOODED NOW and the board
re-rank. A persistent badge marks injection; reset clears it.

## 12-hour briefing

One click → a deterministic one-pager (markdown/CSV download) of everything that
acts in the next 12 hours, with actions and provenance — built from the same cards
you see on the board.
