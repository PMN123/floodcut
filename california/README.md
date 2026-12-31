# California gauges

[Latest readings](https://pmn123.github.io/floodcut/) · [December 31 replay](https://pmn123.github.io/floodcut/#replay)

This page is a separate browser client. The public portfolio and the [local demo](../docs/RUNBOOK.md) serve the same five files. The chart and the replay require no Python API, account, API key or third-party chart library.

## What each request means

- A station summary comes from [NOAA NWPS](https://api.water.noaa.gov/nwps/v1/docs/). Each station uses its own minor flood stage in feet. Selecting a station loads its detailed observed and forecast series. If the feeds update at different times, the most recent valid observation wins.
- At stations with a matching USGS identifier, a second request checks [USGS Water Data](https://api.waterdata.usgs.gov/docs/) for parameter `00065` in feet. Its reading is shown separately with its own timestamp. It never replaces the NOAA reading.
- [National Weather Service](https://api.weather.gov/alerts/active?area=CA) bulletins are statewide. An empty, current result is distinct from a failed, expired or outdated feed. A warning count represents bulletins, not the number of rivers in flood.

The browser fetches the data on entry to Latest, on manual refresh and every 15 minutes while visible. It rejects non-California stations, mismatched codes, invalid units and placeholder values. The chart breaks at large gaps. It reports the first forecast sample across the threshold without guessing the precise crossing time.

## Reproduce the saved comparison

`snapshot.js` contains a 24-hour observation window plus one lead-in hour and the forecasts available for the following day. It records NOAA data read on December 31, 2026 at 19:36 UTC. Opening the replay directly makes no provider requests. It never stands in for a failed live request.

The [capture script](../scripts/capture-california.cjs) consumes responses already saved on disk. For each identifier in [data.js](data.js) it expects the station JSON and the combined `/stageflow` JSON. For example, save [MWEC1](https://api.water.noaa.gov/nwps/v1/gauges/MWEC1) as `mwec1.json` and [its series](https://api.water.noaa.gov/nwps/v1/gauges/MWEC1/stageflow) as `mwec1_stageflow.json`. Use the time the capture finished. The command writes to standard output so the recorded comparison is preserved.

```sh
node scripts/capture-california.cjs ./responses 2026-12-31T19:36:40Z
node --test tests/california.test.cjs
```

Water levels can be provisional. Stage is relative to the station’s reference point. There is no validated mapping from these six gauges to road access.
