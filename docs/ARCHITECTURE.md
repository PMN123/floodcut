# FloodCut architecture

```
 Live sources           Ingestion              Store                    API              Web app
 USGS IV (gauges) ──┐   ingest/fetch_usgs   ┌─ PostGIS (production) ┌─ FastAPI      ┌─ React + MapLibre
 USGS RTFI        ──┼─▶ ingest/fetch_rtfi ─▶┤   api/db/schema.sql   │  /regions     │  Action Board
 NWS/NWPS fcst    ──┤   ingest/fetch_nws    │   + pgRouting         │  /actions     │  Timeline (replay)
 OSM (static)     ──┘   ingest/fetch_osm    └─ SQLite LocalStore    │  /live        │  Map (GeoJSON+markers)
                        ingest/scheduler       (dev/demo, same      │  /routes      │  Route Mode
                        (15-min loop,           semantics)          │  /facilities  │  Evidence Drawer
                         raw cache +                                │  /sources     │  Facilities/Sources
                         source_runs)          Engine (pure,        │  /timeline    │  Replay + inject
                                               regression-tested)   └─ /briefing    └─ Briefing export
```

## Design decisions (and why)

**Pure engine, ported not rewritten.** `api/floodcut/engine.py` is a line-faithful port
of the validated Phase 2 demo engine. `tests/test_engine_regression.py` locks the known
Helene numbers (RP1 +1.75h … RP5 +10.35h, hospital isolation +7.25h, board order, +3 ft
inject re-rank). Any divergence fails CI. This preserved the verified narrative while
moving to real geometry and live data.

**Dual store, one contract.** `store/base.py` defines the interface; `LocalStore`
(SQLite) runs anywhere with `pip install` and powers dev/demo/tests; `PostGISStore`
(psycopg + PostGIS + pgRouting) is the production backend (`docker compose up -d db`,
`make db-init`). `tests/test_store_conformance.py` runs the SAME suite against both —
set `DATABASE_URL` and the PostGIS path is validated identically. Spatial specifics:
RTFI→segment matching is shapely in local mode and KNN (`<->`) SQL in PostGIS;
routing is the regression-tested engine dijkstra on the in-memory graph by default,
with `floodcut_route()` (pgr_dijkstra) available server-side for the deployed path.

**Stateless replay API.** `now / horizon / inject` travel as query parameters. Every
response is reproducible — no server session, no hidden state, trivially cacheable,
and the video demo can be re-run identically take after take.

**Deterministic decisions.** Recommendations come from transparent rules
(`engine.recommend`); the 12-hour briefing is assembled from the same cards the board
shows. No generative model exists anywhere in the decision path.

**Two regions, two claims.** `erwin_tn` (replay on the real EMBT1 gauge + official NWS
categories/impact statements, modeled replay values, labeled) carries the narrative;
`monroe_in` (real RTFI points currently flooding, live refresh, real timestamps)
carries the real-time claim. Neither overclaims.

**Region bundles.** One JSON per region (`data/regions/<id>/region.json`) holds gauges,
graph, impacts, facilities, sources, and integrity labels. `ingest/fetch_osm.py --merge`
swaps the modeled graph for real OSM geometry in place; everything downstream recomputes.

**Offline-first map.** MapLibre with a dark canvas + GeoJSON layers + DOM markers —
no tile server or glyph server required, so the demo is deterministic on camera; an
OSM raster basemap is a one-click toggle when online.

## Engine semantics (contract)

- `stage_at`: piecewise-linear over horizon breakpoints, +inject × per-gauge factor
- `crossing_hour`: 0.05-h scan, first stage ≥ threshold, 2-dp rounding
- `status_at`: flooded ≤ now < unsafe ≤ now+horizon < watch ≤ 24h < open
- `dijkstra`: edges removed once their impact point has crossed by view hour
- `isolation_hour`: 0.25-h scan for first unreachability
- `build_cards` sort keys: crossing ×1.05 (infra), isolation ×0.98 (facility),
  ×0.99 (community) — facility cards float up at equal time
- `route_compare`: normal (no closures) / current-safe (now) / forecast-safe
  (now+horizon) + last reliable departure (0.05-h scan)
- `forecast_crossing`: first NWS forecast point at/above threshold (real forecast
  time-to-threshold; labeled fallback when no forecast is issued)

## Costs

Runs on a single small VM (Fly.io/Render free-to-$5 tier) + managed Postgres or
Supabase; the static front end deploys to Vercel/Netlify free tier. LocalStore mode
runs on a laptop with zero infrastructure — cost-awareness is a rubric line item.
