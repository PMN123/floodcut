"""Cache gauge responses separately from the modeled region data."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
RAW_DIR = os.path.join(REPO, "data", "raw")

# make `floodcut` importable when running workers directly
sys.path.insert(0, os.path.join(REPO, "api"))

from floodcut.measurements import load_snapshot, stage_in_feet, timestamp  # noqa: E402


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def fetch_json(url: str, timeout: float = 30.0):
    import httpx
    r = httpx.get(url, timeout=timeout, follow_redirects=True,
                  headers={"User-Agent": "FloodCut/0.3"})
    r.raise_for_status()
    return r.json()


def save_raw_file(source: str, url: str, payload, fetched_at: str | None = None) -> str:
    fetched_at = fetched_at or now_iso()
    os.makedirs(RAW_DIR, exist_ok=True)
    instant = timestamp(fetched_at)
    if instant is None:
        raise ValueError("Missing capture timestamp")
    fname = f"{instant:%Y-%m-%d}_{source}_{instant:%H%M%S_%f}.json"
    path = os.path.join(RAW_DIR, fname)
    with open(path, "x", encoding="utf-8") as f:
        json.dump({"_meta": {"fetched_at": fetched_at, "url": url, "source": source},
                   "body": payload}, f, indent=1)
    return path


def get_store():
    from floodcut.store import get_store as _gs
    return _gs()


def get_payload(url: str, source: str, cache_key: str, from_file: str | None, store):
    """Read the original metadata offline. Only an explicit fetch writes a cache."""
    if from_file:
        return load_snapshot(from_file)
    payload = fetch_json(url)
    fetched = now_iso()
    save_raw_file(cache_key, url, payload, fetched)
    store.save_raw(source, fetched, url, payload)
    return payload, fetched
