# Run FloodCut locally

## First launch

Start at the repository root with Python 3.10 or later, Node.js 20.19 or later in
the 20.x series, or Node.js 22.12 or later, npm and Make. Setup downloads dependencies into `.venv/`
and `web/node_modules/`.

```sh
make setup
make demo
```

Open [the replay](http://127.0.0.1:5173/). The terminal prints the address.
Ctrl-C stops the server. To change the port, run `make demo PORT=5174`.

After setup, the default replay works offline. One Python process serves the
built client at `/` and the [API](http://127.0.0.1:5173/api/health) at
`/api`. The launcher builds the client before serving it, binds only to
`127.0.0.1` and starts no ingestion workers. It ignores existing database and
region settings, loads the bundled regions into SQLite in memory and discards
the store on exit. An occupied port stops the launch before the build.

Without Make, use the equivalent commands from the same directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r api/requirements.txt
(cd web && npm ci)
.venv/bin/python scripts/demo.py --port 5173
```

The shell shortcut `./scripts/start-demo.sh` accepts the same options.
`make setup PYTHON3=python3.12` selects the interpreter for creating the
environment. To run an existing environment, set `PYTHON` to its interpreter,
for example `PYTHON=/path/to/venv/bin/python make demo`.

## Check the three views

1. In **Erwin**, choose **+6h** and **Compare routes**. Station 4 still has
   a 10-minute path to Unicoi County Hospital. At **+12h** there is no ground
   route. The modeled path closes at 19:03. The facility board first detects
   isolation at its next quarter-hour check, 19:15. These times describe
   simulated connectivity. They cannot establish a safe departure time.
2. Choose **Monroe Lake**. The July 14, 2026 recording compares one 547.67 ft
   NOAA observation with 12 surveyed thresholds. It reached 10 of them.
   The **Latest** tab reads the local store and starts empty in the isolated
   demo. The optional **Online basemap** requests OpenStreetMap tiles.
3. Open the [California recording](http://127.0.0.1:5173/california/#replay)
   for an offline view. The **California gauges** link opens
   [the latest readings](http://127.0.0.1:5173/california/) and contacts
   public data services from the browser. Its feeds run independently of
   the local Python workers.

Restart the demo after editing source files. For a quick API check, open
[`/api/health`](http://127.0.0.1:5173/api/health) and
[`/api/regions`](http://127.0.0.1:5173/api/regions). The full route list
is in the [OpenAPI document](http://127.0.0.1:5173/api/openapi.json).

## Verify the implementation

| Command | What it runs |
| --- | --- |
| `make test` | Python API and ingestion tests, web unit tests and California data tests |
| `make verify` | All tests, a production client build with `VITE_API_URL=/api`, and two NetworkX comparisons |
| `make bench` | Ten paired timing sweeps on the saved Erwin road graph |

The [routing checks](../benchmarks/README.md) cover 86 bridge closures and
3,360 modeled node-pair comparisons. The benchmark prints JSON to stdout.
Run without Python's `-O` flag so assertions remain active.

With Playwright and Chromium separately installed, leave `make demo`
running and use another terminal for the browser checks. They exercise the
real API, keyboard navigation, replay, recording, retry and mobile layout.
The test blocks requests outside loopback.

```sh
cd web
npm run test:browser -- http://127.0.0.1:5173/
```

## Development servers and optional feeds

Stop the demo first. In separate terminals run `make api` and `make web`.
The client on port 5173 calls the API on port 8000 directly. For example,
[the development health endpoint](http://127.0.0.1:8000/health) has no
`/api` prefix. The API reloads when Python source changes.

The default development store is `data/floodcut.sqlite`. To change it, set
`FLOODCUT_DB` to the same absolute path in the API and worker terminals.
`FLOODCUT_REGIONS` selects a different region bundle directory. A nonempty
`DATABASE_URL` selects PostGIS instead of SQLite.

To fetch Monroe observations once, run `make ingest`. For a continuous
refresh of both regions, run `.venv/bin/python ingest/scheduler.py` in its
own terminal. This contacts upstream services immediately and then every
15 minutes until Ctrl-C. Both options need network access. A successful
retrieval can contain an old measurement. Check the observation timestamp
in Monroe's **Latest** view. The Erwin replay always uses its modeled levels.

The optional map experiment reads the saved road graph without a network
request.

```sh
.venv/bin/python ingest/fetch_osm.py --region erwin_tn --offline --merge
```

Review the candidate in `data/regions/erwin_tn/region.osm.json`. Dropping
`--offline` downloads a new `osm_graph.latest.json`. Neither operation
replaces the shipped graph or validated region bundle. The replay uses
16 modeled links. The larger street network provides map context and
benchmark inputs. Snapping schematic facilities to arbitrary nearby roads
changes the topology and can remove the isolation event entirely.

## Optional PostGIS development

The Compose service binds to loopback on port 5433 and uses local development
credentials. The pinned database image is amd64, so an ARM host needs x86
emulation in Docker. The SQLite demo runs natively. With Docker Compose
and `psql` installed, initialize the schema and start the development API.

```sh
make db-up
make db-init
DATABASE_URL=postgresql://floodcut:floodcut@127.0.0.1:5433/floodcut make api
```

The application seeds region bundles when the store opens. Stop the API
with Ctrl-C and the local database with `docker compose stop db`. The
Compose volume retains its data.

Tests ignore the application's `DATABASE_URL`. To include PostGIS
conformance tests, explicitly set `FLOODCUT_TEST_DATABASE_URL` to a
**separate, initialized, disposable database** with
[`api/db/schema.sql`](../api/db/schema.sql) applied. These tests write
to that database. Leave the variable unset for the default SQLite suite.
