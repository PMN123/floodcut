# Region lock decision — 2026-07-04 (M0 exit)

Per `PHASE3_PLAN.md` §7, FloodCut ships two regions. Both are now **locked**.

## Narrative region: Erwin / Unicoi County, TN (`erwin_tn`)

Unchanged from the plan — the Hurricane Helene 2024 Nolichucky flood and the Unicoi County
Hospital evacuation. New in Phase 3: the region is now driven by the **real** gauge and
**real** NWS threshold data, verified live on 2026-07-04:

- **USGS 03465500 / NWS EMBT1 "Nolichucky River at Embreeville"** (the accurate label,
  fixing the Phase 2 known limitation). Live observed 1.26 ft @ 2026-07-04 16:30Z, with an
  active NWS forecast series (HGIFF) → true forecast time-to-threshold is possible.
- **Official NWS flood categories:** action 10 / minor 12 / moderate 16 / major 20 ft.
- **Official record crest: 33.88 ft, 2024-09-27 (Helene)** — established by high-water
  marks (gauge was destroyed). Prior record 24.0 ft (1901). This replaces the Phase 2
  demo's "exceeded 30 ft" phrasing with the official number.
- **14 real NWS impact statements** tied to stages at this gauge (e.g. 17 ft: "Low spots
  along Hwy 107 between Embreeville and Erwin might flood"; 13 ft: "Portions of AJ Willis
  Road will flood") — real RTFI-style thresholds for the narrative region, from
  `api.water.noaa.gov/nwps/v1/gauges/EMBT1` (snapshot in `data/raw/`).

The Helene replay hydrograph and the six scenario impact points (RP1–RP6) remain
**modeled/illustrative and labeled as such**; the real impact statements above are shown
alongside them as *observed NWS statements* with provenance.

## Live-proof region: Monroe Lake / Monroe County, IN (`monroe_in`)

Chosen from the RTFI flooding set snapshot taken 2026-07-04 (`data/raw/2026-07-04_rtfi_flooding.json`):

| Candidate | Active flooding points | Notes |
| --- | --- | --- |
| **Monroe Lake, IN (03372400 / MONI3)** | **12** | Multiple *road* impacts (Stipp Rd, Friendship Rd, McGowan Rd, Cleve Butcher Rd, Moores Creek Rd, Paynetown approach) + ramps/beaches. Single gauge → simple join. OHRFC/NWS crosswalk present. |
| Cagles Mill Lake, IN (03358900 / CAGI3) | 2 | Road + facility. Backup. |
| Patoka Lake, IN (03374498 / PRLI3) | 1 | Beach only. |
| Boca Res., CA / San Miguel R., CO / Mt Morris, NY | 1–2 each | Non-road or datum-style points. |

**Decision: Monroe County, Indiana** — the densest currently-flooding RTFI cluster, with
genuine road-closure impacts updating live. The plan anticipated "likely GA/IN"; IN it is.
Cagles Mill (same OHRFC/WFO IND pipeline) is the fallback if Monroe recedes before filming.

Caveats recorded: Monroe Lake is a reservoir — its stage lives in pool-elevation parameters,
and `waterservices.usgs.gov/nwis/iv` returned an empty series for 00065/62615 on 2026-07-04.
The RTFI API itself carries a current `gage_height` per reference point (550.69 ft at
snapshot), so the ingestion worker uses USGS IV when available and falls back to RTFI's
embedded gauge height, recording which source fed each observation in `source_runs`.
