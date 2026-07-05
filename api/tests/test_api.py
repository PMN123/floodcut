"""API smoke tests — the M1 exit gate: cards + routes + isolation for Erwin
from ingested data, plus the live region path."""
import os
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["FLOODCUT_DB"] = str(tmp_path_factory.mktemp("db") / "api.sqlite")
    from floodcut.store import reset_store
    reset_store()
    from floodcut.main import app
    # feed the live region from the raw RTFI snapshot (offline)
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    sys.path.insert(0, os.path.join(repo, "ingest"))
    import fetch_rtfi
    fetch_rtfi.run(from_file=os.path.join(repo, "data", "raw",
                                          "2026-07-04_rtfi_flooding.json"))
    yield TestClient(app)
    reset_store()


def test_regions(client):
    ids = {r["id"] for r in client.get("/regions").json()}
    assert {"erwin_tn", "monroe_in"} <= ids


def test_actions_baseline_erwin(client):
    r = client.get("/regions/erwin_tn/actions", params={"now": 0, "horizon": 6}).json()
    assert r["mode"] == "replay"
    assert [c["id"] for c in r["cards"]][:5] == ["RP1", "RP2", "RP4", "RP3", "FAC_H"]
    fac_h = next(c for c in r["cards"] if c["id"] == "FAC_H")
    assert fac_h["clock"] == "19:15"
    assert "REPLAY" in r["integrity"]


def test_actions_inject_reranks(client):
    r = client.get("/regions/erwin_tn/actions",
                   params={"now": 0, "horizon": 0, "inject": 3}).json()
    assert r["cards"][0]["id"] == "RP1"
    assert r["cards"][0]["sev"] == "flooded"


def test_routes_judge_moment(client):
    r = client.get("/regions/erwin_tn/routes",
                   params={"from": "S4", "to": "H", "now": 0, "horizon": 12}).json()
    assert r["normal"]["time"] == 10
    assert r["forecast"]["time"] is None            # +12h: NO ground route
    assert r["last_reliable_departure"] == "19:03"


def test_facilities(client):
    r = client.get("/regions/erwin_tn/facilities", params={"horizon": 12}).json()
    byname = {f["name"]: f for f in r["facilities"]}
    assert byname["Unicoi County Hospital"]["isolation_hour"] == 7.25
    assert byname["Unicoi County Hospital"]["reachable_at_view"] is False
    assert byname["Unicoi Co. Shelter (Erwin School)"]["isolation_hour"] is None
    assert byname["Unicoi Co. Shelter (Erwin School)"]["reachable_at_view"] is True


def test_live_region_from_snapshot(client):
    r = client.get("/regions/monroe_in/live").json()
    assert r["mode"] == "live"
    assert r["count"] == 12
    assert r["flooding"] == 12                       # pool 550.69 exceeds all thresholds
    stipp = next(c for c in r["cards"] if "Stipp" in c["title"])
    assert stipp["observed"] == 550.69
    assert stipp["observed_source"] == "rtfi_fallback"
    assert stipp["margin_ft"] == pytest.approx(6.69)
    assert any(run["source"] == "rtfi" for run in r["freshness"])


def test_timeline(client):
    r = client.get("/regions/erwin_tn/timeline").json()
    assert r["horizons"][0]["stages"]["noli"] == 11.6
    assert r["horizons"][3]["clock"] == "00:00"      # +12h from 12:00 base


def test_sources_freshness(client):
    r = client.get("/regions/erwin_tn/sources").json()
    assert "rtfi" in r["registry"]
    assert any(run["source"] == "rtfi" for run in r["runs"])


def test_briefing_formats(client):
    b = client.get("/regions/erwin_tn/briefing").json()
    assert any(c["id"] == "FAC_H" for c in b["window"])
    md = client.get("/regions/erwin_tn/briefing", params={"format": "md"}).text
    assert "12-hour operational briefing" in md
    assert "no generative" in md.lower()
    csv_text = client.get("/regions/erwin_tn/briefing", params={"format": "csv"}).text
    assert "Nolichucky Ave bridge" in csv_text
