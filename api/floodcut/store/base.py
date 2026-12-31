"""Shared storage contract for local SQLite and optional PostGIS."""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional

from ..models import validate_region


class Store(ABC):
    def close(self) -> None:
        """Release persistent connections. The PostGIS store uses one per operation."""

    # ---- regions
    def seed_from_bundles(self, bundles_dir: str) -> None:
        """Validate the whole set before updating any persisted region."""
        documents = []
        for path in sorted(Path(bundles_dir).glob("*/region.json")):
            with path.open(encoding="utf-8") as f:
                doc = json.load(f)
            errors = validate_region(doc)
            if doc.get("id") != path.parent.name:
                errors.append("region id must match the directory name")
            if errors:
                raise ValueError(f"Invalid bundle {path}: {', '.join(errors)}")
            documents.append(doc)
        if not documents:
            raise ValueError(f"No region bundles found under {bundles_dir}")
        for doc in documents:
            self.put_region(doc)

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
