# FloodCut — Lifeline Access Graph

Phase 3 product for the IEEE Response Quest Challenge 2026.
**Predict access loss before floods turn roads into rescue problems.**

FloodCut fuses USGS Real-Time Flood Impact (RTFI) surveyed thresholds, live USGS gauges,
NWS/NWPS forecasts, road graphs, and critical-facility data into a **timed access-loss
forecast + ranked action board**: which roads, bridges, facilities, and communities lose
access next, when, and what to do before the window closes.

## Monorepo layout

```
floodcut/
├── api/          FastAPI backend + engine (Python)
│   ├── floodcut/     engine.py, models.py, store/ (postgis + local), main.py
│   ├── db/           schema.sql (PostGIS + pgRouting DDL)
│   └── tests/        regression + conformance + API tests
├── ingest/       Ingestion workers (USGS IV, RTFI, NWS/NWPS, OSM, scheduler)
├── web/          React + MapLibre front end (Vite)
├── data/
│   ├── raw/          timestamped raw API snapshots (provenance cache)
│   └── regions/      region bundles (erwin_tn, monroe_in)
└── docs/         architecture, data sources, responsible data, user guide, runbook
```

## Two regions

- **erwin_tn** — narrative region. Hurricane Helene 2024 replay (Nolichucky River /
  Unicoi County Hospital), driven by the real Embreeville gauge (USGS 03465500 / NWS EMBT1)
  and its official NWS flood categories + impact statements. Replay values labeled *modeled*.
- **monroe_in** — live-proof region. Monroe Lake, IN (USGS 03372400 / NWS MONI3): the
  RTFI reference points that are **actually flooding right now**, updating on a refresh loop
  with real timestamps.

## Quick start (local, no database needed)

```bash
cd api && pip install -r requirements.txt
uvicorn floodcut.main:app --reload            # API on :8000 (uses LocalStore/SQLite)
cd ../web && npm install && npm run dev       # UI on :5173
```

## Production mode (PostGIS + pgRouting)

```bash
docker compose up -d db
make db-init                                   # applies api/db/schema.sql
export DATABASE_URL=postgresql://floodcut:floodcut@localhost:5433/floodcut
uvicorn floodcut.main:app                      # now uses PostGISStore
```

## Live ingestion

```bash
python ingest/fetch_usgs.py --region erwin_tn
python ingest/fetch_rtfi.py
python ingest/fetch_nws.py --region erwin_tn
python ingest/fetch_osm.py --region erwin_tn   # real OSM road graph (requires network)
python ingest/scheduler.py                     # 15-min refresh loop for all of the above
```

## Tests

```bash
cd api && pytest                # engine regression + store conformance + API smoke
# With a PostGIS instance up, the same conformance suite also runs against PostGISStore:
DATABASE_URL=postgresql://floodcut:floodcut@localhost:5433/floodcut pytest
```

The engine regression test reproduces the validated Helene scenario numbers
(RP1 +1.75h … RP5 +10.35h, hospital isolation +7.25h) — the trust backbone from Phase 2.

See `docs/RUNBOOK.md` for the full run/deploy guide and `docs/ARCHITECTURE.md` for design.
