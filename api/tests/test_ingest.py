"""Offline tests for feed normalization, provenance and the RTFI fallback."""
import json
import os
from pathlib import Path

import pytest

import common
import fetch_nws
import fetch_osm
import fetch_rtfi
import fetch_usgs

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
RAW = os.path.join(REPO, "data", "raw")


def _load(name):
    with open(os.path.join(RAW, name)) as f:
        return json.load(f)["body"]


def test_rtfi_normalize_snapshot():
    pts = fetch_rtfi.normalize(_load("2026-07-04_rtfi_flooding.json"))
    assert len(pts) == 19
    monroe = [p for p in pts if p["nwis_id"] == "03372400"]
    assert len(monroe) == 12
    assert all(p["is_flooding"] for p in monroe)
    stipp = next(p for p in monroe if "Stipp" in p["statement"])
    assert stipp["threshold"] == 544.0
    assert stipp["gage_height"] == 550.69


def test_monroe_reference_points_match_the_saved_rtfi_records(store):
    region = store.get_region("monroe_in")
    records = fetch_rtfi.normalize(_load("2026-07-04_rtfi_flooding.json"))
    source = {p["rtfi_id"]: p for p in records if p["nwis_id"] == region["gauges"]["moni"]["usgs_site"]}
    assert {p["rtfi_id"] for p in region["impacts"].values()} == source.keys()
    for point in region["impacts"].values():
        row = source[point["rtfi_id"]]
        assert point["thr"] == row["threshold"] and row["unit"] == "ft"
        assert (point["lat"], point["lon"]) == (row["lat"], row["lon"])


def test_usgs_parse_iv_empty_series_is_tolerated():
    # Monroe Lake reservoir quirk: IV returns an empty timeSeries
    payload = {"value": {"timeSeries": []}}
    assert fetch_usgs.parse_iv(payload) == []


def test_usgs_parse_iv_normal():
    payload = {"value": {"timeSeries": [{
        "sourceInfo": {"siteCode": [{"value": "03465500"}]},
        "variable": {"variableName": "Gage height, ft"},
        "values": [{"value": [{"value": "1.50", "qualifiers": ["P"],
                               "dateTime": "2026-06-05T03:30:00.000-04:00"}]}],
    }]}}
    out = fetch_usgs.parse_iv(payload)
    assert out == [{"site": "03465500", "value": 1.5,
                    "ts": "2026-06-05T03:30:00.000-04:00",
                    "variable": "Gage height, ft", "qualifiers": ["P"]}]


def test_rtfi_fallback_feeds_monroe_gauge(tmp_path, monkeypatch):
    """End-to-end offline: seed store, run RTFI from snapshot, expect a
    fallback observation on monroe_in's gauge (IV series empty for reservoirs)."""
    monkeypatch.setenv("FLOODCUT_DB", str(tmp_path / "t.sqlite"))
    from floodcut.store import reset_store, get_store
    reset_store()
    result = fetch_rtfi.run(from_file=os.path.join(RAW, "2026-07-04_rtfi_flooding.json"))
    assert result["flooding_points"] == 19
    store = get_store()
    obs = store.latest_observations("monroe_in")
    assert obs["moni"]["value"] == 550.69
    assert obs["moni"]["source"] == "rtfi_fallback"
    runs = store.source_runs()
    assert any(r["source"] == "rtfi" and r["status"] == "ok" for r in runs)
    reset_store()


def test_rtfi_snapshot_preserves_time_and_does_not_replace_newer_data(store):
    path = os.path.join(RAW, '2026-07-04_rtfi_flooding.json')
    fetch_rtfi.run(from_file=path)
    assert store.latest_observations('monroe_in')['moni']['ts'] == '2026-07-04T17:45:00Z'
    store.save_observation('monroe_in', 'moni', 540.0, '2026-09-25T12:00:00Z', 'nwps')
    fetch_rtfi.run(from_file=path)
    assert store.latest_observations('monroe_in')['moni']['value'] == 540.0


def test_rtfi_new_fallback_refreshes_previous_but_preserves_recent_primary(store, monkeypatch):
    monkeypatch.setattr(common, 'fetch_json', lambda url: _load('2026-07-04_rtfi_flooding.json'))
    monkeypatch.setattr(common, 'save_raw_file', lambda *args: None)
    monkeypatch.setattr(common, 'now_iso', lambda: '2026-09-25T12:00:00Z')
    store.save_observation('monroe_in', 'moni', 549.0, '2026-09-25T11:45:00Z', 'rtfi_fallback')
    fetch_rtfi.run()
    assert store.latest_observations('monroe_in')['moni']['value'] == 550.69
    store.save_observation('monroe_in', 'moni', 540.0, '2026-09-25T12:05:00Z', 'nwps')
    monkeypatch.setattr(common, 'now_iso', lambda: '2026-09-25T12:10:00Z')
    fetch_rtfi.run()
    assert store.latest_observations('monroe_in')['moni']['value'] == 540.0


@pytest.mark.parametrize('value,unit', [(-9999, 'ft'), (-999, 'ft'), ('NaN', 'ft'), ('inf', 'ft'), ('bad', 'ft'), (3, 'm')])
def test_invalid_stage_is_not_a_water_level(value, unit):
    from common import stage_in_feet
    assert stage_in_feet(value, unit) is None


def test_usgs_filters_no_data_and_mixed_units():
    payload = {'value': {'timeSeries': [{
        'sourceInfo': {'siteCode': [{'value': '03465500'}]},
        'variable': {'variableName': 'height', 'unit': {'unitCode': 'ft'}, 'noDataValue': -9999},
        'values': [{'value': [
            {'value': '-9999', 'dateTime': '2026-09-25T12:00:00Z'},
            {'value': 'NaN', 'dateTime': '2026-09-25T12:00:00Z'},
            {'value': '2.5', 'dateTime': '2026-09-25T12:00:00Z'}]}]
    }]}}
    assert [item['value'] for item in fetch_usgs.parse_iv(payload)] == [2.5]
    payload['value']['timeSeries'][0]['variable']['unit']['unitCode'] = 'm'
    assert fetch_usgs.parse_iv(payload) == []


def test_cached_gauge_times_and_ids_are_preserved(monkeypatch):
    from floodcut.store import get_store

    monkeypatch.setattr(common, "fetch_json", lambda *_: pytest.fail("unexpected network call"))
    site = os.path.join(RAW, "2026-07-04_usgs_iv_03465500.json")
    gauge = os.path.join(RAW, "2026-07-04_nwps_embt1.json")
    store = get_store()
    assert fetch_usgs.run("erwin_tn", site)["gauges_saved"] == 1
    assert store.latest_observations("erwin_tn")["noli"]["ts"] == "2026-06-05T03:30:00.000-04:00"
    assert store.source_runs()[0]["fetched_at"] == "2026-07-04T17:44:00Z"
    assert fetch_nws.run("erwin_tn", gauge)["observations"] == 1
    observed = store.latest_observations("erwin_tn")["noli"]
    assert observed["value"] == 1.26 and observed["ts"] == "2026-07-04T16:30:00Z"
    assert store.source_runs()[0]["fetched_at"] == "2026-07-04T17:46:00Z"
    assert fetch_nws.run("monroe_in", gauge)["observations"] == 0
    assert fetch_usgs.run("monroe_in", site)["gauges_saved"] == 0
    assert store.latest_observations("monroe_in") == {}


@pytest.mark.parametrize("fetched", [None, "2026-07-04T12:30:00", "bad"])
def test_offline_cache_requires_absolute_retrieval_time(tmp_path, fetched):
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps({"_meta": {"fetched_at": fetched}, "body": []}))
    with pytest.raises(ValueError, match="fetched_at"):
        common.load_snapshot(path)


def test_forecast_requires_actual_issue_time_and_filters_invalid_points(monkeypatch):
    from floodcut.store import get_store

    observed = _load("2026-07-04_nwps_embt1.json")
    valid = "2026-07-04T19:00:00Z"
    forecast = {"primaryUnits": "ft", "data": [
        {"validTime": valid, "primary": 2.0},
        {"validTime": valid, "primary": "Infinity"},
        {"validTime": valid, "primary": -999},
        {"validTime": valid, "primary": 10, "primaryUnit": "m"},
        {"validTime": "2026-07-04T20:00:00", "primary": 10},
    ]}
    monkeypatch.setattr(common, "fetch_json", lambda url: forecast if url.endswith("/forecast") else observed)
    monkeypatch.setattr(common, "save_raw_file", lambda *args: None)
    result = fetch_nws.run("erwin_tn")
    store = get_store()
    assert result["observations"] == 1 and result["forecasts"] == 0
    assert store.source_runs()[0]["status"] == "fallback"
    assert store.latest_forecast("erwin_tn", "noli") is None
    forecast["issuedTime"] = "2026-07-04T18:00:00Z"
    assert fetch_nws.run("erwin_tn")["forecasts"] == 1
    assert store.latest_forecast("erwin_tn", "noli") == {
        "issued": forecast["issuedTime"], "series": [{"validTime": valid, "primary": 2.0}]}


def test_rtfi_rejects_mixed_units_and_no_data():
    points = [{"active": True, "gage_height": stage, "unit": unit}
              for stage, unit in [("NaN", "ft"), (-999, "ft"), (5, "m"), (True, "ft")]]
    assert all(p["gage_height"] is None for p in fetch_rtfi.normalize(points))


def test_cache_capture_cannot_replace_recorded_fixture(monkeypatch, tmp_path):
    monkeypatch.setattr(common, "RAW_DIR", str(tmp_path))
    fixture = tmp_path / "2026-07-14_nwps_moni3_2058.json"
    fixture.write_text("saved")
    capture = common.save_raw_file("nwps_moni3", "local", {}, "2026-07-14T20:58:13Z")
    assert fixture.read_text() == "saved"
    assert common.load_snapshot(capture) == ({}, "2026-07-14T20:58:13Z")


def test_road_graph_refresh_and_merge_leave_shipped_inputs_untouched(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch_osm, "REPO", tmp_path)
    monkeypatch.setattr(fetch_osm, "save_raw_file", lambda *args: None)
    ways = [{"nodes": [1, 2], "tags": {"highway": "primary"},
             "geometry": [{"lon": -82, "lat": 36}, {"lon": -82.01, "lat": 36}]}]
    monkeypatch.setattr(fetch_osm, "fetch_ways", lambda bbox: ways)
    folder = tmp_path / "data" / "regions" / "test"
    folder.mkdir(parents=True)
    original = {"bbox": [35, -83, 37, -81], "impacts": {}, "nodes": {
        "S": {"lon": -82, "lat": 36, "label": "Station", "type": "ems"}}}
    (folder / "region.json").write_text(json.dumps(original))
    frozen = {"_meta": {"fetched_at": "2026-07-04T17:46:00Z", "ways": 1},
              **fetch_osm.build_graph(ways)}
    (folder / "osm_graph.json").write_text(json.dumps(frozen))
    result = fetch_osm.run("test", merge=True)
    assert Path(result["file"]).name == "osm_graph.latest.json"
    assert "S" in json.loads(Path(result["review_file"]).read_text())["nodes"]
    assert json.loads((folder / "region.json").read_text()) == original
    assert json.loads((folder / "osm_graph.json").read_text()) == frozen
    monkeypatch.setattr(fetch_osm, "fetch_ways", lambda *_: pytest.fail("unexpected network call"))
    assert Path(fetch_osm.run("test", offline=True)["file"]).name == "osm_graph.json"
