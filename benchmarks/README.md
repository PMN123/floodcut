# What happens when a bridge closes?

On the saved Erwin road graph, closing one bridge segment at a time forced
**36 detours** and disconnected **50 endpoint pairs**. The Python router
agreed with NetworkX in all 86 cases.

Run both checks from the repository root after installing [the API dependencies](../api/requirements.txt).
Each command reads the bundled data and prints JSON with the inputs’ SHA-256 hashes.

```sh
.venv/bin/python benchmarks/evaluate.py
.venv/bin/python benchmarks/bench.py
```

## Two independent checks

| Graph | Test | NetworkX reference | Result |
|---|---|---|---|
| [Erwin road extract](../data/regions/erwin_tn/osm_graph.json) | Compare travel between each bridge segment’s endpoints before and after removing that segment | Bellman–Ford | 86 baseline routes and 86 closures agreed |
| [Modeled replay](../data/regions/erwin_tn/region.json) | Check all 105 unordered pairs of 15 nodes under all 32 combinations of five closure groups | Floyd–Warshall | 2,420 reachable pairs and 940 disconnections agreed |

The [checks](routing_cases.py) keep parallel links separate and verify the endpoints,
every traversed edge, the total travel time and exclusion of the closed link.
Some replay combinations never occur on the timeline.

The July 14, 2026 extract has 3,697 nodes and 4,550 undirected segments.
A physical bridge may span several segments. A disconnected pair can have a
route outside the map. Travel costs come from length and road class. These
tests measure agreement between algorithms on the same assumptions.

## What takes the time?

The [application router](../api/floodcut/engine.py) rebuilds its adjacency list
for each query. The [prototype](bench.py) builds it once per sweep and skips
closed segments during each search. Both recompute all 86 paths.

On December 12, 2026, an Apple M5 Max ran the same batch in **175 ms versus
58 ms** at the median. This was a separate offline experiment after the October
submission. It excludes API calls, data loading and forecast work.

| Ten paired sweeps per run | Rebuild 86 times | Build once |
|---|---:|---:|
| [Original run](timing-2026-12-12.json) | 174.56 ms | 58.15 ms |
| [Repeat](replication-2026-12-12.json) | 178.76 ms | 57.46 ms |

Each run warms up both implementations and alternates which goes first.
The timer covers graph construction, search and path reconstruction.
Outside the timer, each route must match the baseline’s time, nodes and edges.
The historical JSON records the original script and engine hashes. The current
scripts report their own hashes and timings.

Road data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the Open Database License (ODbL).
