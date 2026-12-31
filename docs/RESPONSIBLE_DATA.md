# Interpreting the data

FloodCut is a demonstration. It supplies no verified road closures, navigable
routes, departure deadlines or emergency instructions. Use official local
guidance for actual conditions.

## What a timestamp means

| Time | Meaning |
|---|---|
| Observation | When the gauge measured the level |
| Retrieval | When a worker obtained the response |
| Issue | When a forecast was published |
| Valid | The time a forecast point describes |
| Replay | An offset from the modeled noon start in Erwin |

The [Monroe recording](../data/raw/2026-07-14_nwps_moni3_2058.json)
evaluates observation age at the original retrieval. It never borrows a
forecast or worker history from the latest view. A missing or invalid saved
file produces an error instead of silently switching data sources.

The **latest** view reads the local store. Without an observation the current
status is unknown. Even a successful fetch can carry old measurements.
A [saved USGS response](../data/raw/2026-07-04_usgs_iv_03465500.json) captured
on July 4 contains a June 5 reading.

- Readings up to 30 minutes old are fresh. After 30 minutes they are aging.
  After 120 minutes the board reports unknown current status and retains
  historical context. A timestamp over five minutes in the future is unknown.
- The [RTFI capture](../data/raw/2026-07-04_rtfi_flooding.json) contains
  heights without measurement times. A fallback height has a retrieval time
  only. It cannot override a dated reading or establish current conditions.
- Forecasts require an issue time no more than 24 hours old. The comparison
  uses the first remaining valid point at or above a threshold. It does not
  interpolate the time between points. Expired or missing coverage is labeled.
- [Input checks](../api/floodcut/measurements.py) reject nonfinite heights,
  missing-value codes and incompatible units. Timestamps need an explicit
  UTC offset. The [ingestion tests](../api/tests/test_ingest.py) cover saved
  responses and gauge identities without contacting external services.

## Scope and attribution

Erwin’s facility locations, road connections, costs, threshold values and
gauge series are illustrative. Confidence labels are scenario assumptions,
not measured probabilities. A test rise changes only the current request.
Markdown and CSV briefings identify the replay and any added rise.

The repository uses no individual health records, household data or patient
registry. The model does not infer a person’s needs or the operating status
of a facility.

The [region notes](REGION_LOCK.md) identify the saved USGS and NOAA/National
Weather Service records. Measurements can be provisional. Geographic data
© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the Open Database License (ODbL). The road graph uses
estimated speeds and treats roads as undirected.
