"""Store conformance suite — the SAME tests run against LocalStore and PostGISStore.

LocalStore runs everywhere. PostGISStore runs when DATABASE_URL is set
(docker compose up -d db && make db-init on the Mac), validating the
production PostGIS path with identical semantics.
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
    if os.environ.get("DATABASE_URL"):
        from floodcut.store.postgis import PostGISStore
        stores.append(pytest.param(
            lambda: PostGISStore(os.environ["DATABASE_URL"]), id="postgis"))
    return stores


@pytest.fixture(params=_stores())
def store(request):
    return request.param()


def test_region_bundles_are_valid():
    for rid in os.listdir(BUNDLES):
        p = os.path.join(BUNDLES, rid, "region.json")
        if os.path.isfile(p):
            with open(p) as f:
                doc = json.load(f)
            assert validate_region(doc) == [], rid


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
