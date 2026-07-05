"""Ingestion worker tests — offline, driven by the raw snapshots in data/raw.

The workers' fetch layer is exercised live on a networked machine; here we
verify normalization, the store contract, and the RTFI gauge-height fallback.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "ingest"))

import fetch_rtfi  # noqa: E402
import fetch_usgs  # noqa: E402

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
