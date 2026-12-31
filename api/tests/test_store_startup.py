"""Concurrent HTTP requests cannot see a partially seeded store."""
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest


def test_relative_sqlite_filename_and_seed_retry(tmp_path, monkeypatch):
    from floodcut import store

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FLOODCUT_DB", "demo.sqlite")
    monkeypatch.setenv("FLOODCUT_REGIONS", str(tmp_path / "missing"))
    with pytest.raises(ValueError, match="No region bundles"):
        store.get_store()
    assert store._store is None
    monkeypatch.delenv("FLOODCUT_REGIONS")
    assert store.get_store().get_region("erwin_tn")
    assert (tmp_path / "demo.sqlite").is_file()


def test_invalid_second_bundle_does_not_partially_seed(tmp_path):
    import json
    from floodcut.store.local import LocalStore

    region_path = Path(__file__).resolve().parents[2] / "data" / "regions" / "erwin_tn" / "region.json"
    region = json.loads(region_path.read_text())
    for name in ("erwin_tn", "invalid"):
        (tmp_path / name).mkdir()
        if name == "invalid":
            region["id"] = name
            region["edges"][0]["min"] = -2
            region["horizons"] = [0, 3, 3, 12, 24]
        (tmp_path / name / "region.json").write_text(json.dumps(region))
    with closing(LocalStore()) as store:
        with pytest.raises(ValueError, match="horizons.*nonnegative travel"):
            store.seed_from_bundles(tmp_path)
        assert store.list_regions() == []


def test_store_is_published_only_after_seed(monkeypatch, tmp_path):
    import floodcut.store as factory
    factory.reset_store()
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('FLOODCUT_DB', str(tmp_path / 'startup.sqlite'))
    started, release = threading.Event(), threading.Event()
    original = factory.LocalStore.seed_from_bundles

    def slow_seed(self, path):
        started.set()
        assert release.wait(2)
        original(self, path)

    monkeypatch.setattr(factory.LocalStore, 'seed_from_bundles', slow_seed)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(factory.get_store)
            assert started.wait(2)
            assert factory._store is None
            second = pool.submit(factory.get_store)
            release.set()
            assert first.result() is second.result()
            assert second.result().get_region('monroe_in') is not None
    finally:
        release.set()
        factory.reset_store()


def test_parallel_api_reads_and_ingestion_share_connection_safely(monkeypatch, tmp_path):
    from datetime import datetime, timezone
    from fastapi.testclient import TestClient
    from floodcut import main
    monkeypatch.setenv("FLOODCUT_DB", str(tmp_path / "concurrent.sqlite"))
    store = main.get_store()
    stamp = datetime.now(timezone.utc).isoformat()
    store.save_observation('monroe_in', 'moni', 538, stamp, 'test')
    store.save_forecast('monroe_in', 'moni', stamp, [{'validTime': stamp, 'primary': 539}])
    paths = ['/health', '/regions', '/regions/monroe_in', '/regions/monroe_in/live',
             '/regions/monroe_in/sources', '/regions/erwin_tn/actions',
             '/regions/erwin_tn/timeline', '/regions/erwin_tn/facilities']

    def exercise(index):
        if index % 9 == 0:
            store.save_observation('monroe_in', 'moni', 538, stamp, 'test')
            store.record_source_run('stress', 'ok', stamp)
        with TestClient(main.app) as client:
            response = client.get(paths[index % len(paths)])
            assert response.status_code == 200, response.text
            return response.json()

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(exercise, range(160)))
    assert len(results) == 160
