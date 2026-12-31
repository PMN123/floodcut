"""Live endpoints must not manufacture forecasts from modeled replay data."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from floodcut import main


def test_live_briefing_is_explicitly_unavailable(store):
    store.put_region({'id': 'live_test', 'mode': 'live', 'gauges': {}, 'impacts': {}})
    response = TestClient(main.app).get('/regions/live_test/briefing')
    assert response.status_code == 400
    assert 'replay' in response.json()['detail'].lower()


@pytest.mark.parametrize('age,expected', [(0, 'fresh'), (45, 'aging'), (121, 'stale')])
def test_observation_freshness_controls_current_status(store, age, expected):
    store.put_region({'id': 'live_test', 'mode': 'live', 'gauges': {'g': {}},
                      'impacts': {'point': {'gauge': 'g', 'thr': 10, 'title': 'Road',
                                            'consequence': 'Access impact', 'confidence': 'High'}}})
    ts = (datetime.now(timezone.utc) - timedelta(minutes=age)).isoformat()
    store.save_observation('live_test', 'g', 12, ts, 'test')
    card = TestClient(main.app).get('/regions/live_test/live').json()['cards'][0]
    assert card['observation_staleness'] == expected
    assert card['status'] == ('unknown' if expected == 'stale' else 'flooding')
    assert card['confidence'] == ('High' if expected == 'fresh' else 'Low')
    assert card['last_observed_status'] == 'flooding'


@pytest.mark.parametrize('ts', [None, '', 'garbage', '2026-09-25T12:00:00', 123])
def test_invalid_times_never_appear_fresh(ts):
    from floodcut.main import _staleness
    assert _staleness(ts) in ('never', 'unknown')


@pytest.mark.parametrize('forecast_age,past_point,expected_crossing', [(1500, False, False), (180, False, True), (0, True, False), (0, False, True)])
def test_forecast_crossing_excludes_expired_predictions(store, forecast_age, past_point, expected_crossing):
    store.put_region({'id': 'live_test', 'mode': 'live', 'gauges': {'g': {}},
                      'impacts': {'point': {'gauge': 'g', 'thr': 10, 'title': 'Road', 'consequence': 'Access'}}})
    now = datetime.now(timezone.utc)
    store.save_observation('live_test', 'g', 5, now.isoformat(), 'test')
    valid = (now + timedelta(hours=-1 if past_point else 1)).isoformat()
    store.save_forecast('live_test', 'g', (now-timedelta(minutes=forecast_age)).isoformat(), [{'validTime': valid, 'primary': 12}])
    card = TestClient(main.app).get('/regions/live_test/live').json()['cards'][0]
    assert card['forecast_crossing'] == (valid if expected_crossing else None)


def test_future_time_is_not_fresh():
    from floodcut.main import _staleness
    assert _staleness((datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()) == 'unknown'


def test_cached_forecast_uses_only_valid_future_stages_in_time_order():
    from floodcut.main import _forecast_window
    now = datetime(2026, 7, 14, 20, 0, tzinfo=timezone.utc)
    forecast = {"issued": "2026-07-14T19:00:00Z", "series": [
        {"validTime": "2026-07-14T23:00:00Z", "primary": 550.5},
        {"validTime": "2026-07-14T21:00:00Z", "primary": "-999"},
        {"validTime": "2026-07-14T20:30:00Z", "primary": "bad"},
        {"validTime": "2026-07-14T21:00:00", "primary": 552},
        {"validTime": "2026-07-14T18:00:00-04:00", "primary": "548.5"},
        {"validTime": "2026-07-14T19:59:59Z", "primary": 559},
    ]}
    age, points = _forecast_window(forecast, now)
    assert age == "aging"
    assert [p["primary"] for p in points] == [548.5, 550.5]


def test_predicted_crossing_ranks_before_non_crossing_open_point(store):
    impacts = {key: {'gauge': key, 'thr': 10, 'title': 'Road closed', 'consequence': 'Closure'} for key in ('safe', 'later', 'early')}
    store.put_region({'id': 'live_test', 'mode': 'live', 'gauges': {key: {} for key in impacts}, 'impacts': impacts})
    now = datetime.now(timezone.utc)
    for key in impacts:
        store.save_observation('live_test', key, 5, now.isoformat(), 'test')
    for key, hours in [('later', 3), ('early', 1)]:
        store.save_forecast('live_test', key, now.isoformat(), [{'validTime': (now+timedelta(hours=hours)).isoformat(), 'primary': 12}])
    cards = TestClient(main.app).get('/regions/live_test/live').json()['cards']
    assert [card['id'] for card in cards] == ['early', 'later', 'safe']
    assert all(card['status'] == 'open' for card in cards)
    assert all(card['title'] == 'Road' for card in cards)
    assert all('Potential impact' in card['consequence'] for card in cards)


def test_source_freshness_is_scoped_to_region(store):
    stamp = datetime.now(timezone.utc).isoformat()
    for lid, site in [('EMBT1', '03465500'), ('MONI3', '03372400')]:
        store.record_source_run('nwps', 'ok', stamp, {'lid': lid})
        store.record_source_run('nwps_forecast', 'ok', stamp, {'lid': lid})
        store.record_source_run('usgs_iv', 'ok', stamp, {'site': site})
    store.record_source_run('rtfi', 'ok', stamp, {'flooding_points': 19})
    client = TestClient(main.app)
    for region, lid, site in [('erwin_tn', 'EMBT1', '03465500'), ('monroe_in', 'MONI3', '03372400')]:
        endpoints = [('/sources', 'runs'), ('', 'freshness')]
        if region == 'monroe_in':
            endpoints.append(('/live', 'freshness'))
        for suffix, key in endpoints:
            runs = client.get(f'/regions/{region}{suffix}').json()[key]
            assert len(runs) == 4
            assert {r['detail']['lid'] for r in runs if 'lid' in r['detail']} == {lid}
            assert {r['detail']['site'] for r in runs if 'site' in r['detail']} == {site}
            assert any(r['source'] == 'rtfi' for r in runs)
