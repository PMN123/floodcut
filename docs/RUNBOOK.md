# Runbook — run, test, deploy, film

## Local (zero-setup: SQLite LocalStore)

```bash
cd floodcut/api && pip install -r requirements.txt
uvicorn floodcut.main:app --port 8000          # API  → http://localhost:8000/docs
cd ../web && npm install && npm run dev        # UI   → http://localhost:5173
```

Feed the live region (real fetches; needs network):

```bash
python ingest/fetch_rtfi.py                    # RTFI flooding points + gauge fallback
python ingest/fetch_usgs.py --region erwin_tn
python ingest/fetch_nws.py  --region erwin_tn  # observed + forecast (EMBT1)
python ingest/scheduler.py                     # or: all of the above every 15 min
```

Offline / deterministic (uses the committed snapshots):

```bash
python ingest/fetch_rtfi.py --from-file data/raw/2026-07-04_rtfi_flooding.json
```

## Real OSM geometry (Ring-1 upgrade, run once per region)

```bash
python ingest/fetch_osm.py --region erwin_tn            # writes osm_graph.json
python ingest/fetch_osm.py --region erwin_tn --merge    # swaps into region.json
cd api && pytest tests/test_engine_regression.py        # re-check narrative anchors!
```

`--merge` re-anchors facilities/impacts to nearest OSM nodes and prints review flags.
**Review flags before filming.** If crossing times shift (different edge minutes),
re-tune impact anchors — the regression test is the guardrail.

## Production (PostGIS + pgRouting)

```bash
docker compose up -d db          # pgrouting/pgrouting image on :5433
make db-init                     # applies api/db/schema.sql
export DATABASE_URL=postgresql://floodcut:floodcut@localhost:5433/floodcut
cd api && pytest                 # conformance suite now ALSO runs against PostGIS
uvicorn floodcut.main:app        # API now uses PostGISStore
```

## Tests

```bash
cd api && pytest -q              # 34 tests: regression + conformance + matching + ingest + API
cd web && npm run build          # frontend build check
```

## Deploy (cheap, per plan §6)

- **API + ingest:** Fly.io or Render (one small instance; run `ingest/scheduler.py`
  as a background process or cron). Set `DATABASE_URL` (Supabase Postgres has PostGIS;
  ask support to enable pgrouting, or run engine-dijkstra mode which needs no extension).
- **Web:** `npm run build` → deploy `web/dist` to Vercel/Netlify; set `VITE_API_URL`.
- Keep the instance up through judging (finalists may be asked to present remotely).

## Filming quick-reference (full script: PHASE3_VIDEO_SCRIPT.md)

1. Erwin replay, board at Now → top-3 risks in <60 s.
2. Timeline +6h → hospital down to one route; **+12h → NO ground route** (judge moment).
3. Route Mode → last reliable departure 19:03.
4. Evidence Drawer → threshold, gauge, confidence, provenance.
5. Switch region → Monroe Lake LIVE, real timestamps, margins vs threshold.
6. Inject +3 ft → board re-ranks, River Rd floods NOW, badge shows.
7. 12-hour briefing → download.
Money shots on replay (deterministic); live region as its own short beat.
