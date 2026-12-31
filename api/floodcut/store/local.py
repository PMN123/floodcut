"""LocalStore — SQLite implementation. Zero-setup dev/demo backend.

Same semantics as PostGISStore; spatial matching uses shapely in
floodcut.matching instead of PostGIS SQL."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from typing import Any, Optional

from ..measurements import timestamp
from .base import Store

_SCHEMA = """
CREATE TABLE IF NOT EXISTS regions (id TEXT PRIMARY KEY, doc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  region_id TEXT NOT NULL, gauge_key TEXT NOT NULL,
  value REAL NOT NULL, ts TEXT NOT NULL, source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS obs_idx ON observations(region_id, gauge_key, ts);
CREATE TABLE IF NOT EXISTS forecasts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  region_id TEXT NOT NULL, gauge_key TEXT NOT NULL,
  issued TEXT NOT NULL, series TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS source_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL, status TEXT NOT NULL,
  fetched_at TEXT NOT NULL, detail TEXT
);
CREATE TABLE IF NOT EXISTS raw_cache (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL, fetched_at TEXT NOT NULL,
  url TEXT NOT NULL, payload TEXT NOT NULL
);
"""


def _timestamp_rank(value):
    parsed = timestamp(value)
    return parsed.timestamp() if parsed else None


class LocalStore(Store):
    def __init__(self, path: str = ":memory:"):
        self.path = path
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.create_function("timestamp_rank", 1, _timestamp_rank)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- regions
    def list_regions(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT doc FROM regions ORDER BY id").fetchall()
        out = []
        for (doc,) in rows:
            d = json.loads(doc)
            out.append({"id": d["id"], "name": d["name"], "mode": d["mode"],
                        "integrity_banner": d.get("integrity_banner", "")})
        return out

    def get_region(self, region_id: str) -> Optional[dict]:
        with self._lock:
            row = self._conn.execute("SELECT doc FROM regions WHERE id=?",
                                     (region_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def put_region(self, doc: dict) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO regions(id, doc) VALUES(?, ?) "
                "ON CONFLICT(id) DO UPDATE SET doc=excluded.doc",
                (doc["id"], json.dumps(doc)))
            self._conn.commit()

    # ---- observations
    def save_observation(self, region_id, gauge_key, value, ts, source) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO observations(region_id, gauge_key, value, ts, source) "
                "VALUES(?,?,?,?,?)", (region_id, gauge_key, value, ts, source))
            self._conn.commit()

    def latest_observations(self, region_id) -> dict[str, dict]:
        # RTFI only has a retrieval time. Prefer any actual observation.
        with self._lock:
            rows = self._conn.execute(
                "SELECT gauge_key, value, ts, source FROM ("
                "SELECT gauge_key, value, ts, source, ROW_NUMBER() OVER ("
                "PARTITION BY gauge_key ORDER BY (source='rtfi_fallback'), "
                "timestamp_rank(ts) DESC, id DESC) rank "
                "FROM observations WHERE region_id=?) WHERE rank=1", (region_id,)).fetchall()
        return {g: {"value": v, "ts": ts, "source": src} for g, v, ts, src in rows}

    # ---- forecasts
    def save_forecast(self, region_id, gauge_key, issued, series) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO forecasts(region_id, gauge_key, issued, series) "
                "VALUES(?,?,?,?)", (region_id, gauge_key, issued, json.dumps(series)))
            self._conn.commit()

    def latest_forecast(self, region_id, gauge_key) -> Optional[dict]:
        with self._lock:
            row = self._conn.execute(
                "SELECT issued, series FROM forecasts WHERE region_id=? AND gauge_key=? "
                "ORDER BY timestamp_rank(issued) DESC, id DESC LIMIT 1", (region_id, gauge_key)).fetchone()
        if not row:
            return None
        return {"issued": row[0], "series": json.loads(row[1])}

    # ---- provenance
    def record_source_run(self, source, status, fetched_at, detail=None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO source_runs(source, status, fetched_at, detail) "
                "VALUES(?,?,?,?)",
                (source, status, fetched_at, json.dumps(detail or {})))
            self._conn.commit()

    def source_runs(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT source, status, fetched_at, detail FROM source_runs "
                "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"source": s, "status": st, "fetched_at": f,
                 "detail": json.loads(d or "{}")} for s, st, f, d in rows]

    def save_raw(self, source, fetched_at, url, payload: Any) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO raw_cache(source, fetched_at, url, payload) "
                "VALUES(?,?,?,?)", (source, fetched_at, url, json.dumps(payload)))
            self._conn.commit()
