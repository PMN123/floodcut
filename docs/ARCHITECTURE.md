# How the access model works

Three modeled approaches connect Station 4 to the hospital. Closing one bridge
can leave the shortest path unchanged. Closing the last bridge makes the hospital
unreachable, even though the hospital itself has no flood threshold.

## Follow one request

```http
GET /regions/erwin_tn/routes?from=S4&to=H&now=0&horizon=6
```

1. [FastAPI](../api/floodcut/main.py) loads the [Erwin scenario](../data/regions/erwin_tn/region.json)
   from the store. Replay hours are offsets from noon. The view must fit in 24 hours.
2. [The engine](../api/floodcut/engine.py) linearly interpolates each modeled
   gauge between hours 0, 3, 6, 12 and 24. It samples every three minutes and
   records the first time each threshold is reached. An optional test rise
   changes the river by the requested amount and the tributary by 55% of it.
3. A link disappears from the undirected graph when its threshold is reached.
   It stays closed. Dijkstra’s algorithm minimizes travel minutes on the
   baseline graph, the graph at `now` and the graph at `now + horizon`.
4. At hour six the Chestoa and Spivey approaches have closed. The remaining
   Nolichucky Ave path still takes ten modeled minutes. At hour twelve,
   `forecast.time` is `null` and the path is empty.

## Why two times appear

The graph can only lose a connection when an edge closes. The router checks
time zero and each distinct closure time. Scrubbing the replay leaves that
history intact. The last hospital connection disappears at **19:03**. The
facility board samples every 15 minutes, so its first check without a path is
**19:15**. A regression test compares both clocks against a full connectivity
sweep with [NetworkX](../api/tests/test_engine_regression.py).

The [board](../api/floodcut/engine.py) orders events by replay hour, lightly
weighting facility (0.98), neighborhood (0.99) and utility (1.05) events.
These are fixed scenario priorities. The [briefing](../api/floodcut/briefing.py)
uses the same cards, separating earlier crossings from the next 12 hours.
The router evaluates the network at a single instant. It cannot tell whether a
traveler would finish a trip before a road closes.

## Where each view gets its data

| View | Input | Computation |
|---|---|---|
| Erwin replay | Fixed graph, gauge series and modeled thresholds | Shortest paths and first disconnection |
| Monroe recording | July 14 NWPS observation and 12 fixed RTFI elevations | Compare levels at retrieval time |
| Monroe latest | Locally stored readings and forecasts | Check observation age and valid forecast times before comparing levels |
| [California](../california/README.md) | Six NOAA gauge summaries, station hydrographs, USGS and NWS | Separate browser client. Compares each station with its own flood stage. No routing. |
| [Routing benchmark](../benchmarks/README.md) | Separate 4,550-segment OpenStreetMap extract | Close each bridge segment independently and compare with NetworkX |

The [React client](../web/src/App.jsx) draws local geometry in MapLibre. The
larger extract supplies street context in Erwin. Only the 16 modeled links
participate in replay routing. Changing regions does not turn a reference
elevation into a road closure.

## Storage and refresh

The [store factory](../api/floodcut/store/__init__.py) validates region bundles
before exposing them. SQLite is the default. An initialized PostGIS database
can store the same JSON plus spatial projections of nodes, edges and impact
points. The API uses Python routing with either store. The optional
[pgRouting function](../api/db/schema.sql) is separate.

Starting the API does not fetch gauge data. Explicit [ingestion](../ingest/)
stores observations and forecasts separately from scenario inputs.
The [region notes](REGION_LOCK.md) trace the two examples to their
files. [Data limitations](RESPONSIBLE_DATA.md) describes how timestamps,
missing records and scope affect interpretation.
