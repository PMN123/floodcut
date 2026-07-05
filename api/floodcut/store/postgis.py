"""PostGISStore — production backend (PostgreSQL + PostGIS + pgRouting).

Apply api/db/schema.sql first (make db-init). Region bundles are stored with
full fidelity in regions.doc (JSONB) AND normalized into spatial tables
(nodes/edges/impacts/gauges/facilities) so PostGIS spatial SQL and pgRouting
work over them. The same conformance test suite that validates LocalStore
runs against this class when DATABASE_URL is set (api/tests/test_store_conformance.py).
"""
from __future__ import annotations

import json
from typing import Any, Optional

from .base import Store


class PostGISStore(Store):
    def __init__(self, url: str):
        import psycopg  # deferred so LocalStore-only installs don't need it
        self._psycopg = psycopg
        self.url = url

    def _conn(self):
        return self._psycopg.connect(self.url)

    # ---- regions
    def seed_from_bundles(self, bundles_dir: str) -> None:
        import os
        if not os.path.isdir(bundles_dir):
            return
        for rid in sorted(os.listdir(bundles_dir)):
            p = os.path.join(bundles_dir, rid, "region.json")
            if os.path.isfile(p):
                with open(p) as f:
                    self.put_region(json.load(f))

    def list_regions(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT doc->>'id', doc->>'name', doc->>'mode', "
                "coalesce(doc->>'integrity_banner','') FROM regions ORDER BY id"
            ).fetchall()
        return [{"id": r[0], "name": r[1], "mode": r[2], "integrity_banner": r[3]}
                for r in rows]

    def get_region(self, region_id: str) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT doc FROM regions WHERE id=%s",
                               (region_id,)).fetchone()
        return row[0] if row else None

    def put_region(self, doc: dict) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO regions(id, doc) VALUES(%s, %s::jsonb) "
                "ON CONFLICT(id) DO UPDATE SET doc=excluded.doc",
                (doc["id"], json.dumps(doc)))
            # normalize into spatial tables
            conn.execute("DELETE FROM edges WHERE region_id=%s", (doc["id"],))
            conn.execute("DELETE FROM nodes WHERE region_id=%s", (doc["id"],))
            conn.execute("DELETE FROM impacts WHERE region_id=%s", (doc["id"],))
            for key, n in doc.get("nodes", {}).items():
                conn.execute(
                    "INSERT INTO nodes(region_id, key, label, type, geom) "
                    "VALUES(%s,%s,%s,%s, ST_SetSRID(ST_MakePoint(%s,%s),4326))",
                    (doc["id"], key, n.get("label", ""), n.get("type", ""),
                     n["lon"], n["lat"]))
            for e in doc.get("edges", []):
                a, b = doc["nodes"][e["a"]], doc["nodes"][e["b"]]
                conn.execute(
                    "INSERT INTO edges(region_id, a, b, min_cost, name, rp, geom, "
                    "cost, reverse_cost) VALUES(%s,%s,%s,%s,%s,%s, "
                    "ST_SetSRID(ST_MakeLine(ST_MakePoint(%s,%s), ST_MakePoint(%s,%s)),4326), "
                    "%s, %s)",
                    (doc["id"], e["a"], e["b"], e["min"], e.get("name", ""),
                     e.get("rp"), a["lon"], a["lat"], b["lon"], b["lat"],
                     e["min"], e["min"]))
            for key, rp in doc.get("impacts", {}).items():
                lat = rp.get("lat") or doc["nodes"].get(rp.get("node", ""), {}).get("lat")
                lon = rp.get("lon") or doc["nodes"].get(rp.get("node", ""), {}).get("lon")
                conn.execute(
                    "INSERT INTO impacts(region_id, key, gauge_key, thr, kind, "
                    "confidence, title, doc, geom) VALUES(%s,%s,%s,%s,%s,%s,%s,"
                    "%s::jsonb, ST_SetSRID(ST_MakePoint(%s,%s),4326))",
                    (doc["id"], key, rp["gauge"], rp["thr"], rp.get("kind", ""),
                     rp.get("confidence", ""), rp.get("title", ""),
                     json.dumps(rp), lon, lat))
            conn.commit()

    # ---- observations
    def save_observation(self, region_id, gauge_key, value, ts, source) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO observations(region_id, gauge_key, value, ts, source) "
                "VALUES(%s,%s,%s,%s,%s)", (region_id, gauge_key, value, ts, source))
            conn.commit()

    def latest_observations(self, region_id) -> dict[str, dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT ON (gauge_key) gauge_key, value, ts, source "
                "FROM observations WHERE region_id=%s "
                "ORDER BY gauge_key, id DESC", (region_id,)).fetchall()
        return {g: {"value": v, "ts": str(ts), "source": src}
                for g, v, ts, src in rows}

    # ---- forecasts
    def save_forecast(self, region_id, gauge_key, issued, series) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO forecasts(region_id, gauge_key, issued, series) "
                "VALUES(%s,%s,%s,%s::jsonb)",
                (region_id, gauge_key, issued, json.dumps(series)))
            conn.commit()

    def latest_forecast(self, region_id, gauge_key) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT issued, series FROM forecasts WHERE region_id=%s AND "
                "gauge_key=%s ORDER BY id DESC LIMIT 1",
                (region_id, gauge_key)).fetchone()
        if not row:
            return None
        return {"issued": str(row[0]), "series": row[1]}

    # ---- provenance
    def record_source_run(self, source, status, fetched_at, detail=None) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO source_runs(source, status, fetched_at, detail) "
                "VALUES(%s,%s,%s,%s::jsonb)",
                (source, status, fetched_at, json.dumps(detail or {})))
            conn.commit()

    def source_runs(self, limit: int = 50) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT source, status, fetched_at, detail FROM source_runs "
                "ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
        return [{"source": s, "status": st, "fetched_at": str(f), "detail": d}
                for s, st, f, d in rows]

    def save_raw(self, source, fetched_at, url, payload: Any) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO raw_cache(source, fetched_at, url, payload) "
                "VALUES(%s,%s,%s,%s::jsonb)",
                (source, fetched_at, url, json.dumps(payload)))
            conn.commit()

    # ---- PostGIS/pgRouting extras (deployed path; see schema.sql)
    def nearest_edge(self, region_id: str, lat: float, lon: float,
                     max_m: float = 250.0) -> Optional[dict]:
        """RTFI point -> nearest road segment via PostGIS KNN."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, a, b, name, rp, "
                "ST_DistanceSphere(geom, ST_SetSRID(ST_MakePoint(%s,%s),4326)) d "
                "FROM edges WHERE region_id=%s "
                "ORDER BY geom <-> ST_SetSRID(ST_MakePoint(%s,%s),4326) LIMIT 1",
                (lon, lat, region_id, lon, lat)).fetchone()
        if not row or row[5] > max_m:
            return None
        return {"edge_id": row[0], "a": row[1], "b": row[2], "name": row[3],
                "rp": row[4], "distance_m": round(row[5], 1)}

    def pgr_route(self, region_id: str, frm: str, to: str,
                  closed_rps: list[str]) -> Optional[dict]:
        """pgRouting dijkstra via the floodcut_route() SQL function."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM floodcut_route(%s, %s, %s, %s)",
                (region_id, frm, to, closed_rps)).fetchall()
        if not rows:
            return None
        return {"time": sum(r[2] for r in rows),
                "edges": [{"a": r[0], "b": r[1], "min": r[2]} for r in rows]}
