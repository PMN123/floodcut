# Why Erwin and Monroe Lake?

Erwin tests how a road network loses connectivity. Monroe Lake tests how
a dated observation compares with published impact elevations. The regions
answer different questions.

## Erwin, Tennessee

The [saved NWS Embreeville record](../data/raw/2026-07-04_nwps_embt1.json)
identifies the Nolichucky River gauge as USGS 03465500 / NWS EMBT1.
High-water marks put the September 27, 2024 Hurricane Helene crest at
33.88 ft. The file also lists flood categories and 14 stage-based impact
statements. Those historical references give context for the exercise.

The [replay](../data/regions/erwin_tn/region.json) uses two illustrative
hydrographs and a 15-node, 16-link graph. The numbers below come from that
scenario with no test rise. They do not reconstruct actual closures.

| Point | Gauge threshold | Replay clock | Effect on modeled links |
|---|---:|---:|---|
| RP1 · River Rd | River 14 ft | 13:45 | Marker only |
| RP2 · Chestoa Pike | River 19.5 ft | 17:00 | Cuts the eastern approach |
| RP4 · Spivey Ave | Tributary 9 ft | 17:09 | Cuts two links at the culvert |
| RP3 · Nolichucky Ave | River 22.5 ft | 19:03 | Cuts the final hospital approach |
| RP6 · Water plant | River 24 ft | 20:27 | Cuts the local spur |
| RP5 · US-19W | River 26 ft | 22:21 | Disconnects Riverview and the care center from Station 4 |

The scenario has six markers and five closure groups. The plant illustrates
why the distinction matters. Its own spur closes at 20:27, yet Station 4
already lost access at 19:03 when the last path through the hospital closed.

The [larger road extract](../data/regions/erwin_tn/osm_graph.json) follows
OpenStreetMap geometry. Connecting the scenario’s illustrative locations to
nearby intersections changes which alternative routes exist. The
[benchmark](../benchmarks/README.md) therefore tests that graph independently.
An experimental `--merge` produces `region.osm.json` for inspection and leaves
the replay unchanged.

## Monroe Lake, Indiana

The [July 4 USGS Real-Time Flood Impact (RTFI) capture](../data/raw/2026-07-04_rtfi_flooding.json)
contains 12 active reference points for USGS 03372400. Six describe roads or
approaches, three describe ramps and three describe beaches. Each [stored
point](../data/regions/monroe_in/region.json) matches a source ID, elevation
and coordinate pair. The capture includes a height of 550.69 ft without a
measurement time.

For the fixed comparison, [NWS MONI3](../data/raw/2026-07-14_nwps_moni3_2058.json)
reported **547.67 ft** on July 14, 2026 at 19:25 UTC. The response was retrieved
at 20:58:13 UTC. Ten elevations were at or below the reading. The gauge’s
flood category was `no_flooding`. A site-specific threshold and a gauge-wide
category describe different conditions. Neither establishes road passability.

This view has no road graph. It compares one reading with reference elevations.
It does not estimate driving times or facility isolation.
