# FloodCut

**1st Place ($30,000), IEEE Response Quest Challenge**

At noon, a fire crew has three ways to reach the hospital. By 6 p.m., two approaches have flooded. The fastest drive still takes ten minutes.

I built FloodCut to answer the question that travel time misses. **When does the last route disappear?**

[Try the Erwin replay](https://pmn123.github.io/#floodcut) · [Check California river gauges](https://pmn123.github.io/floodcut/) · [Read the routing code](api/floodcut/engine.py)

[![The modeled 18:00 route from Station 4 to Unicoi County Hospital. One approach remains open and the model puts its loss at 19:03.](docs/images/erwin-six-hours.png)](https://pmn123.github.io/#floodcut)

## Follow the last route

In this modeled Hurricane Helene replay in Erwin, Tennessee, the river and a tributary rise at different rates. Each crossing has a water level at which the model closes its road. FloodCut removes closed links and runs Dijkstra’s algorithm from Station 4.

| Replay time | What changes | Hospital access |
|---|---|---|
| 12:00 | All three approaches are open | 10 minutes |
| 17:00 | The Chestoa Pike approach closes | 10 minutes |
| 17:09 | The Spivey Avenue approach closes | 10 minutes |
| 19:03 | The last link on Nolichucky Avenue closes | No ground route |
| 19:15 | The next facility check runs | Isolation appears on the board |

Why two times? The [route calculation](api/floodcut/engine.py) checks water levels every three minutes. The facility board samples every fifteen. The [regression tests](api/tests/test_engine_regression.py) check both results. The clock starts at noon and runs for 24 hours.

## Run the app

Use Python 3.10 or newer and Node 22.12 or newer. From the repository root, run

```sh
make setup
make demo
```

Open [127.0.0.1:5173](http://127.0.0.1:5173). Choose **+6h**, then **Compare routes**. Move to **+12h** and switch to **Facilities**. The demo uses in-memory SQLite and bundled roads. Once the dependencies are installed, the replay works offline.

## Compare the data

- [California](https://pmn123.github.io/floodcut/) reads six NOAA gauges in the browser. Pick a river to see its last day of observations, the next day’s forecast and the first forecast sample across its flood stage. The [December 31 replay](https://pmn123.github.io/floodcut/#replay) preserves a specific forecast so it stays possible to inspect after conditions change.
- [Monroe Lake, Indiana](docs/REGION_LOCK.md) compares a recorded NOAA observation of **547.67 ft** with 12 surveyed USGS impact thresholds. It reached **10 of 12**. The gauge’s own flood category was still “no flooding.” A local impact threshold and the gauge’s flood stage answer different questions.

Erwin’s water levels, closure thresholds and drive times are modeled. California and Monroe show gauge data. None of these views establishes road safety, a verified closure or a safe departure time. For current warnings, use the [National Weather Service](https://www.weather.gov/alerts).

## Check the router

```sh
make verify
make bench
```

I closed **86 bridge segments** one at a time on a 4,550-edge OpenStreetMap extract. For each, I asked whether a driver could still get from one end to the other. FloodCut and NetworkX agreed on **36 detours and 50 disconnected pairs**. On the smaller replay graph, they also agreed on all **3,360** pairs of endpoints and closure patterns.

A separate prototype reused the graph across the 86 searches. That cut the median time for the whole sweep from **175 ms to 58 ms** in ten paired runs on an M5 Max. The [benchmark and recorded runs](benchmarks/README.md) measure routing on a fixed graph. They say nothing about the accuracy of a flood forecast.

[User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Data sources and limits](docs/RESPONSIBLE_DATA.md) · [Development setup](docs/RUNBOOK.md)

Road data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
