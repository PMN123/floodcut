"""Offline API contract for the modeled replay, saved gauge and local feeds."""
import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fetch_rtfi
from floodcut.main import app


@pytest.fixture
def client():
    raw = Path(__file__).resolve().parents[2] / "data" / "raw"
    fetch_rtfi.run(from_file=raw / "2026-07-04_rtfi_flooding.json")
    with TestClient(app) as client:
        yield client


def test_regions(client):
    ids = {r["id"] for r in client.get("/regions").json()}
    assert {"erwin_tn", "monroe_in"} <= ids


def test_cors_allows_only_loopback_sites(client):
    for origin in ("http://localhost:5173", "http://127.0.0.1:8888", "https://[::1]"):
        response = client.get("/health", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin
    external = client.get("/health", headers={"Origin": "https://example.org"})
    assert "access-control-allow-origin" not in external.headers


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
    assert "marker" in r["cards"][0]["action"]["body"]


def test_route_lost_before_twelve_hours(client):
    r = client.get("/regions/erwin_tn/routes",
                   params={"from": "S4", "to": "H", "now": 0, "horizon": 12}).json()
    assert r["normal"]["time"] == 10
    assert r["forecast"]["time"] is None            # +12h: NO ground route
    assert r["access_loss_time"] == "19:03"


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
    assert r["flooding"] == 0                        # historical snapshot is not current
    assert all(c["last_observed_status"] == "flooding" for c in r["cards"])
    assert all(c["observation_staleness"] == "unknown" for c in r["cards"])
    stipp = next(c for c in r["cards"] if "Stipp" in c["title"])
    assert stipp["observed"] == 550.69
    assert stipp["observed_source"] == "rtfi_fallback"
    assert stipp["observed_ts"] is None
    assert stipp["fallback_retrieved_at"] == "2026-07-04T17:45:00Z"
    assert stipp["margin_ft"] == pytest.approx(6.69)
    assert any(run["source"] == "rtfi" for run in r["freshness"])


def test_recorded_snapshot_is_independent_of_live_store(client):
    from datetime import datetime, timezone
    from floodcut.store import get_store

    url = "/regions/monroe_in/live?snapshot=2026-07-14"
    recorded = client.get(url).json()
    assert recorded["mode"] == "recorded" and "RECORDED" in recorded["integrity"]
    assert recorded["snapshot_retrieved"] == "2026-07-14T20:58:13Z"
    assert recorded["observations"]["moni"]["ts"] == "2026-07-14T19:25:00Z"
    assert recorded["freshness"] == [] and recorded["forecasts"] == {"moni": None}
    assert recorded["count"] == 12 and recorded["flooding"] == 10
    assert all(c["observed"] == 547.67 and c["observation_staleness"] == "aging"
               for c in recorded["cards"])

    store = get_store()
    stamp = datetime.now(timezone.utc).isoformat()
    store.save_observation("monroe_in", "moni", 530, stamp, "nwps_observed")
    store.record_source_run("nwps", "ok", stamp, {"lid": "MONI3"})
    assert client.get("/regions/monroe_in/live").json()["flooding"] == 0
    assert client.get(url).json() == recorded


def test_missing_or_mismatched_snapshot_never_falls_back_to_live(client, monkeypatch):
    from floodcut import main

    assert client.get("/regions/monroe_in/live?snapshot=").status_code == 404
    assert client.get("/regions/monroe_in/live?snapshot=2026-07-15").status_code == 404
    monkeypatch.setitem(main._RECORDED, ("monroe_in", "2026-07-04"),
                        ("2026-07-04_nwps_embt1.json", "moni"))
    assert client.get("/regions/monroe_in/live?snapshot=2026-07-04").status_code == 503


@pytest.mark.parametrize("path", [
    "erwin_tn/live", "monroe_in/timeline", "monroe_in/routes?from=S4&to=H",
    "monroe_in/facilities", "monroe_in/actions?inject=3",
])
def test_mode_specific_endpoints(client, path):
    assert client.get(f"/regions/{path}").status_code == 400


@pytest.mark.parametrize("path", [
    "actions?inject=NaN", "timeline?now=-inf", "timeline?inject=1e309",
    "actions?inject=-1", "actions?now=12&horizon=13", "routes?from=S4&to=H&now=-1",
    "routes?from=S4", "facilities?horizon=25", "briefing?now=13", "briefing?format=xml",
])
def test_invalid_replay_inputs_return_validation_errors(client, path):
    assert client.get(f"/regions/erwin_tn/{path}").status_code == 422


def test_timeline(client):
    r = client.get("/regions/erwin_tn/timeline").json()
    assert r["horizons"][0]["stages"]["noli"] == 11.6
    assert r["horizons"][3]["clock"] == "00:00"      # +12h from 12:00 base
    end = client.get("/regions/erwin_tn/timeline?now=24").json()
    assert [entry["h"] for entry in end["horizons"]] == [0]


def test_sources_freshness(client):
    r = client.get("/regions/erwin_tn/sources").json()
    assert "rtfi" in r["registry"]
    assert any(run["source"] == "rtfi" for run in r["runs"])


def test_briefing_formats(client):
    b = client.get("/regions/erwin_tn/briefing").json()
    assert any(c["id"] == "FAC_H" for c in b["window"])
    md = client.get("/regions/erwin_tn/briefing", params={"format": "md"}).text
    assert "12-hour replay briefing" in md
    assert "These times describe the model only." in md
    csv_text = client.get("/regions/erwin_tn/briefing", params={"format": "csv"}).text
    assert "Nolichucky Ave bridge" in csv_text


def test_late_replay_preserves_prior_crossings_without_new_alerts(client):
    late = client.get("/regions/erwin_tn/briefing?now=12").json()
    assert not late["window"]
    assert len(late["earlier"]) == 9
    markdown = client.get("/regions/erwin_tn/briefing?now=12&format=md&inject=3").text
    assert "Test rise +3 ft" in markdown
    assert "No new crossings" in markdown and "Already crossed" in markdown


def test_csv_retains_replay_and_injection_provenance(client):
    response = client.get("/regions/erwin_tn/briefing?format=csv&inject=3&now=1")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert rows
    assert all(row["mode"] == "modeled replay" and row["inject_ft"] == "3.0"
               and row["replay_clock"] == "13:00" for row in rows)
