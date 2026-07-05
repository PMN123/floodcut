"""Shared ingestion plumbing: fetch, raw-response cache, source_runs freshness.

Every worker follows the same contract (PHASE3_PLAN §6):
  fetch -> save raw (data/raw + store.raw_cache) -> normalize -> store
  -> record_source_run(ok | error | fallback) with detail.
Workers never overwrite region bundles' modeled values; live observations and
forecasts live in their own tables and are labeled by source at the API layer.
"""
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


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_json(url: str, timeout: float = 30.0):
    import httpx
    r = httpx.get(url, timeout=timeout, follow_redirects=True,
                  headers={"User-Agent": "FloodCut/0.3 (IEEE Response Quest entry)"})
    r.raise_for_status()
    return r.json()


def save_raw_file(source: str, url: str, payload, fetched_at: str | None = None) -> str:
    fetched_at = fetched_at or now_iso()
    os.makedirs(RAW_DIR, exist_ok=True)
    fname = f"{fetched_at[:10]}_{source}_{fetched_at[11:13]}{fetched_at[14:16]}.json"
    path = os.path.join(RAW_DIR, fname)
    with open(path, "w") as f:
        json.dump({"_meta": {"fetched_at": fetched_at, "url": url, "source": source},
                   "body": payload}, f, indent=1)
    return path


def get_store():
    from floodcut.store import get_store as _gs
    return _gs()


def load_json_file(path: str):
    with open(path) as f:
        doc = json.load(f)
    return doc.get("body", doc)
