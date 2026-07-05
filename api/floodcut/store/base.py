"""Store interface — identical semantics for LocalStore (SQLite) and PostGISStore.

The engine itself is pure and operates on region dicts; the store persists
region bundles, gauge observations, forecasts, source-run freshness, and the
raw-response cache. Routing on the in-memory graph uses the regression-tested
engine dijkstra; PostGISStore additionally exposes pgRouting for the deployed
path (see api/db/schema.sql, function floodcut_route)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class Store(ABC):
    # ---- regions
    @abstractmethod
    def seed_from_bundles(self, bundles_dir: str) -> None: ...

    @abstractmethod
    def list_regions(self) -> list[dict]: ...

    @abstractmethod
    def get_region(self, region_id: str) -> Optional[dict]: ...

    @abstractmethod
    def put_region(self, doc: dict) -> None: ...

    # ---- observations (live gauge/pool heights)
    @abstractmethod
    def save_observation(self, region_id: str, gauge_key: str, value: float,
                         ts: str, source: str) -> None: ...

    @abstractmethod
    def latest_observations(self, region_id: str) -> dict[str, dict]: ...

    # ---- forecasts (NWS/NWPS hydrographs)
    @abstractmethod
    def save_forecast(self, region_id: str, gauge_key: str, issued: str,
                      series: list[dict]) -> None: ...

    @abstractmethod
    def latest_forecast(self, region_id: str, gauge_key: str) -> Optional[dict]: ...

    # ---- provenance / freshness
    @abstractmethod
    def record_source_run(self, source: str, status: str, fetched_at: str,
                          detail: Optional[dict] = None) -> None: ...

    @abstractmethod
    def source_runs(self, limit: int = 50) -> list[dict]: ...

    @abstractmethod
    def save_raw(self, source: str, fetched_at: str, url: str, payload: Any) -> None: ...
