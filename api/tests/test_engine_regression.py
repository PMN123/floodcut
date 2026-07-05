"""THE TRUST BACKBONE — regression test reproducing the validated Phase 2 numbers.

These golden values were verified in Node against the demo engine
(FloodCut_Demo.html) and documented in CLAUDE.md §5:

  RP1 +1.75h (13:45) · RP2 +5.00h (17:00) · RP4 +5.15h (17:09)
  RP3 +7.05h (19:03) · RP6 +8.45h (20:27) · RP5 +10.35h (22:21)
  Hospital isolation +7.25h (19:15) · Nursing/Riverview +10.5h (22:30)
  Normal S4->H route 10 min · Inject +3ft: RP1 floods now, RP2/RP4 ~ +3.4h

If any assertion here fails, the port has diverged from the validated engine.
"""
import json
import math
import os

import pytest

from floodcut import engine

HERE = os.path.dirname(os.path.abspath(__file__))
REGION_PATH = os.path.join(HERE, "..", "..", "data", "regions", "erwin_tn", "region.json")


@pytest.fixture(scope="module")
def region():
    with open(REGION_PATH) as f:
        return json.load(f)


@pytest.fixture(scope="module")
def crossings(region):
    return engine.compute_crossings(region)


GOLDEN_CROSSINGS = {
    "RP1": 1.75, "RP2": 5.00, "RP4": 5.15,
    "RP3": 7.05, "RP6": 8.45, "RP5": 10.35,
}
GOLDEN_CLOCKS = {
    "RP1": "13:45", "RP2": "17:00", "RP4": "17:09",
    "RP3": "19:03", "RP6": "20:27", "RP5": "22:21",
}


def test_crossing_hours_match_validated_demo(crossings):
    for rp, want in GOLDEN_CROSSINGS.items():
        assert crossings[rp] == pytest.approx(want, abs=1e-9), rp


def test_crossing_clocks(region, crossings):
    base = region["clock_base_minutes"]
    for rp, want in GOLDEN_CLOCKS.items():
        assert engine.clock_from_hour(crossings[rp], base) == want, rp


def test_hospital_isolation(region, crossings):
    assert engine.isolation_hour(region, "S4", "H", crossings) == pytest.approx(7.25)
    assert engine.clock_from_hour(7.25, 720) == "19:15"


def test_nursing_and_riverview_isolation(region, crossings):
    assert engine.isolation_hour(region, "S4", "NH", crossings) == pytest.approx(10.5)
    assert engine.isolation_hour(region, "S4", "RV", crossings) == pytest.approx(10.5)


def test_shelter_and_jcmc_stable_through_24h(region, crossings):
    assert engine.isolation_hour(region, "S4", "SH", crossings) == math.inf
    assert engine.isolation_hour(region, "S4", "JCMC", crossings) == math.inf


def test_normal_route_to_hospital_is_10_minutes(region, crossings):
    r = engine.dijkstra(region, "S4", "H", crossings, -1.0)
    assert r["time"] == 10
    assert r["path"] == ["S4", "J1", "J2", "Bnol", "H"]


def test_hospital_single_fragile_route_at_plus6(region, crossings):
    # At +6h Chestoa (RP2, 5.0) and Spivey (RP4, 5.15) are out; only Nolichucky Ave holds.
    r = engine.dijkstra(region, "S4", "H", crossings, 6.0)
    assert r["time"] != math.inf
    assert any(e.get("rp") == "RP3" for e in r["edges"])
    # At +12h the hospital is fully isolated — the judge moment.
    assert engine.dijkstra(region, "S4", "H", crossings, 12.0)["time"] == math.inf


def test_board_ranking_baseline(region):
    cards = engine.build_cards(region, now=0.0, horizon=0.0)
    ids = [c["id"] for c in cards]
    assert ids == ["RP1", "RP2", "RP4", "RP3", "FAC_H", "RP6", "FAC_NH", "RP5", "FAC_RV"]


def test_inject_3ft_reranks(region):
    cx = engine.compute_crossings(region, inject=3.0)
    assert cx["RP1"] == 0.0                      # River Rd floods NOW
    assert cx["RP2"] == pytest.approx(3.40)      # Chestoa pulled to ~+3.4h
    assert cx["RP4"] == pytest.approx(3.40)      # Spivey pulled to ~+3.4h
    cards = engine.build_cards(region, now=0.0, horizon=0.0, inject=3.0)
    assert cards[0]["id"] == "RP1" and cards[0]["sev"] == "flooded"


def test_route_compare_last_reliable_departure(region):
    rc = engine.route_compare(region, "S4", "H", now=0.0, horizon=12.0)
    assert rc["normal"]["time"] == 10
    assert rc["isolation_hour"] == pytest.approx(7.05)   # graph loses S4->H when RP3 crosses
    assert rc["last_reliable_departure"] == "19:03"
    assert rc["forecast"]["time"] == math.inf            # +12h: no ground route


def test_status_semantics():
    assert engine.status_at(5.0, now=6.0, horizon=0.0) == "flooded"
    assert engine.status_at(5.0, now=0.0, horizon=6.0) == "unsafe"
    assert engine.status_at(5.0, now=0.0, horizon=3.0) == "watch"
    assert engine.status_at(30.0, now=0.0, horizon=3.0) == "open"


def test_live_impact_status():
    rp = {"thr": 544.0}
    assert engine.live_impact_status(rp, 550.69)["status"] == "flooding"
    assert engine.live_impact_status(rp, 543.2)["status"] == "near"
    assert engine.live_impact_status(rp, 540.0)["status"] == "open"
    assert engine.live_impact_status(rp, None)["status"] == "unknown"


def test_forecast_crossing():
    series = [{"validTime": "2026-07-04T18:00:00Z", "primary": 9.0},
              {"validTime": "2026-07-05T00:00:00Z", "primary": 12.5},
              {"validTime": "2026-07-05T06:00:00Z", "primary": 15.0}]
    assert engine.forecast_crossing(series, 12.0) == "2026-07-05T00:00:00Z"
    assert engine.forecast_crossing(series, 20.0) is None
