"""SQLite and PostGIS share the same storage tests.

LocalStore runs everywhere. Set FLOODCUT_TEST_DATABASE_URL only for an
initialized, disposable PostGIS database. These tests modify its tables.
"""
import json
import os

import pytest

from floodcut.models import validate_region
from floodcut.store.local import LocalStore

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLES = os.path.abspath(os.path.join(HERE, "..", "..", "data", "regions"))


def _stores():
    stores = [pytest.param(lambda: LocalStore(":memory:"), id="local")]
    if os.environ.get("FLOODCUT_TEST_DATABASE_URL"):
        from floodcut.store.postgis import PostGISStore
        stores.append(pytest.param(
            lambda: PostGISStore(os.environ["FLOODCUT_TEST_DATABASE_URL"]), id="postgis"))
    return stores


@pytest.fixture(params=_stores())
def store(request):
    candidate = request.param()
    yield candidate
    candidate.close()


def test_region_bundles_are_valid():
    for rid in os.listdir(BUNDLES):
        p = os.path.join(BUNDLES, rid, "region.json")
        if os.path.isfile(p):
            with open(p) as f:
                doc = json.load(f)
            assert validate_region(doc) == [], rid
            for point in doc["impacts"].values():
                assert set(point["sources"]) <= doc["sources"].keys()
                if doc["mode"] == "replay":
                    assert "rtfi" not in point["sources"]
                    assert "surveyed" not in point["thr_type"].lower()


def test_seed_and_get(store):
    store.seed_from_bundles(BUNDLES)
    regions = store.list_regions()
    ids = {r["id"] for r in regions}
    assert {"erwin_tn", "monroe_in"} <= ids
    erwin = store.get_region("erwin_tn")
    assert erwin["mode"] == "replay"
    assert len(erwin["edges"]) == 16
    assert len(erwin["impacts"]) == 6
    monroe = store.get_region("monroe_in")
    assert monroe["mode"] == "live"
    assert len(monroe["impacts"]) == 12


def test_observations_roundtrip(store):
    store.seed_from_bundles(BUNDLES)
    store.save_observation("erwin_tn", "noli", 1.26, "2026-07-04T16:30:00Z", "nwps")
    store.save_observation("erwin_tn", "noli", 1.31, "2026-07-04T16:45:00Z", "usgs_iv")
    obs = store.latest_observations("erwin_tn")
    assert obs["noli"]["value"] == 1.31
    assert obs["noli"]["source"] == "usgs_iv"


def test_forecast_roundtrip(store):
    store.seed_from_bundles(BUNDLES)
    series = [{"validTime": "2026-07-04T18:00:00Z", "primary": 1.3}]
    store.save_forecast("erwin_tn", "noli", "2026-07-04T17:00:00Z", series)
    fc = store.latest_forecast("erwin_tn", "noli")
    assert fc["series"][0]["primary"] == 1.3
    assert store.latest_forecast("erwin_tn", "creek") is None


def test_source_runs_freshness(store):
    store.record_source_run("rtfi", "ok", "2026-07-04T17:45:00Z", {"points": 19})
    store.record_source_run("usgs_iv", "fallback", "2026-07-04T17:46:00Z",
                            {"reason": "empty IV series; used RTFI gage_height"})
    runs = store.source_runs()
    assert runs[0]["source"] == "usgs_iv" and runs[0]["status"] == "fallback"
    assert runs[1]["detail"]["points"] == 19


def test_observation_uses_measurement_time_not_arrival_order(store):
    store.seed_from_bundles(BUNDLES)
    store.save_observation('erwin_tn', 'ordering_test', 10, '2026-09-25T14:00:00Z', 'usgs_iv')
    store.save_observation('erwin_tn', 'ordering_test', 4, '2026-09-25T08:00:00-04:00', 'nwps_observed')
    result = store.latest_observations('erwin_tn')['ordering_test']
    assert result['value'] == 10
    assert result['source'] == 'usgs_iv'


def test_undated_fallback_does_not_hide_measured_height(store):
    store.save_observation("monroe_in", "fallback_test", 550, "2026-07-14T20:58:13Z", "rtfi_fallback")
    store.save_observation("monroe_in", "fallback_test", 547.67, "2026-07-14T19:25:00Z", "nwps_observed")
    result = store.latest_observations("monroe_in")["fallback_test"]
    assert result["value"] == 547.67 and result["source"] == "nwps_observed"


def test_forecast_uses_issue_time_not_arrival_order(store):
    store.seed_from_bundles(BUNDLES)
    store.save_forecast('erwin_tn', 'ordering_test', '2026-09-25T14:00:00Z', [{'primary': 10}])
    store.save_forecast('erwin_tn', 'ordering_test', '2026-09-25T08:00:00-04:00', [{'primary': 4}])
    assert store.latest_forecast('erwin_tn', 'ordering_test')['series'][0]['primary'] == 10
