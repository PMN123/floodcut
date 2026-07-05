# Responsible data handling

Treated as a first-class constraint (rubric category 3), not an afterthought.

## Labeling — observed / forecast / modeled / inferred; live / replayed / injected

- Every region carries an `integrity_banner` rendered permanently in the UI header.
- `erwin_tn` is a **replay**: the event, the gauge (USGS 03465500 / NWS EMBT1
  "Nolichucky River at Embreeville" — the accurate label, fixing the Phase 2
  limitation), the official NWS flood categories, and the NWS impact statements are
  REAL; the replay hydrograph, thresholds RP1–RP6, road topology, and populations are
  modeled and labeled as such on every surface (banner, cards via `thr_type`,
  Evidence Drawer limitations, briefing header, sources registry `kind`).
- `monroe_in` is **live**: real RTFI reference points and thresholds with real fetch
  timestamps; USGS/NWS provisional-data caveats surfaced in the drawer.
- Test-data injection (+3 ft) shows a persistent **⚠ TEST INJECTION** badge in the
  status strip and is stamped into any briefing generated while active.
- Stale data lowers confidence and is labeled (fresh/aging/stale in Sources) —
  never hidden.

## No PII

- Vulnerability context is **aggregate only** (HHS emPOWER tract/ZIP counts, FEMA NRI
  county/tract indices) and described in-product as prioritization context — never an
  individual registry. No names, addresses, or individual health data exist anywhere
  in the system.
- No social media ingestion; no scraping of individuals.

## Deterministic decisions

- Recommendations come from transparent rules (`engine.recommend`,
  facility card templates). No generative model is in the decision path.
- The 12-hour briefing is assembled deterministically from the same cards the board
  shows and says so in its footer.

## Provenance

- Every card exposes its gauge, threshold, threshold type, confidence, and sources;
  the Evidence Drawer is one click from any recommendation.
- Ingestion workers cache raw responses (`data/raw/`, `raw_cache` table) and record
  every run in `source_runs` (ok / error / fallback with reasons) — e.g. the Monroe
  Lake reservoir IV quirk is recorded as an explicit `fallback` with its reason.

## Licenses

USGS/NOAA: public domain (provisional-data caveats shown). OSM: ODbL, attributed on
the map. HIFLD/emPOWER/NRI: public/agency terms, aggregate use. All within the
challenge's IP terms; no third-party trademarks in the product or video.
