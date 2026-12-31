# Walk through FloodCut

Start with the [six-step replay](https://pmn123.github.io/#floodcut) for a browser walkthrough. Use [the local app](RUNBOOK.md) to inspect road segments, run the extra water-level scenario and export a briefing.

## Check how a ten-minute drive disappears

1. In **Erwin, TN**, choose **+6h**. Open the Chestoa Pike or Spivey Avenue card. Each card connects a modeled threshold to the water level that crossed it. Escape returns focus to the card.
2. Select **Compare routes** and leave Unicoi County Hospital selected. Station 4 can still reach it in ten minutes over Nolichucky Avenue. **Without closures** is a baseline for comparison.
3. Select **+12h**. The baseline still shows a ten-minute route. With closures applied, the graph has no path. Under **Facilities**, the first quarter-hour check without hospital access is 19:15. The final approach closed at 19:03 on the finer simulation clock.
4. Return to **Overview**, click **Reset**, then **Test +3 ft rise**. Compare the crossing times with the original run. **Export briefing** gives a 12-hour summary that carries the modeled scenario and test setting. Reset before comparing with the baseline.

Roads shown in white are geographic context. Only the colored model links participate in routing. The optional online basemap needs an internet connection. See [the graph assumptions](ARCHITECTURE.md) before interpreting the travel times.

## Check a recording against local thresholds

Switch to **Monroe Lake, IN**. The recording uses a July 14, 2026 observation of 547.67 feet. Compare the 544-foot Stipp Road threshold with the 549-foot upper Cleve Butcher Road threshold. Open a card to see the reference point and height difference.

**Latest** reads a separate store. The isolated demo starts without observations. A blank or stale reading means the status is unknown. The [runbook](RUNBOOK.md) covers optional ingestion. Monroe has no modeled road network.

## Read a California hydrograph

Open [California gauges](https://pmn123.github.io/floodcut/) and choose a station. On phones, use the station menu. The green line shows observed values, the dashed line shows forecasts and the orange horizontal line marks local flood stage. Tap the plot or focus it and use the arrow keys. Home and End jump to the first and last samples.

In [the December 31, 2026 replay](https://pmn123.github.io/floodcut/#replay), choose **Mark West Creek**. At 10:45 a.m. Pacific the gauge read 57.70 feet, 2.70 feet above flood stage. Follow the dashed line to the first sample below the threshold. The 5 a.m. Pacific forecast for January 1 was 54.94 feet. The replay retains the original forecast even after later observations arrive.

**Latest** fetches fresh information when opened or refreshed. It hides readings more than two hours old and forecasts issued more than twelve hours ago. [The adapter](../california/data.js) keeps forecasts, observations and NWS bulletins separate. **Warnings**, **Watches** and **Advisories** cover areas across California, including places outside the six gauges. Expand a row to read the issuing office’s description.

These views cannot identify a passable road. Use [NWS alerts](https://www.weather.gov/alerts), [Caltrans](https://quickmap.dot.ca.gov/) and local emergency authorities for current decisions.
