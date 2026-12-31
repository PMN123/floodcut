"""Use bundled SQLite by default or PostGIS when DATABASE_URL is set."""
from __future__ import annotations

import atexit
import os
import threading

from .base import Store
from .local import LocalStore

_store: Store | None = None
_store_lock = threading.Lock()


def get_store() -> Store:
    global _store
    with _store_lock:
        if _store is None:
            url = os.environ.get("DATABASE_URL")
            if url:
                from .postgis import PostGISStore
                candidate = PostGISStore(url)
            else:
                candidate = LocalStore(os.environ.get("FLOODCUT_DB", _default_sqlite_path()))
            try:
                candidate.seed_from_bundles(_bundles_dir())
            except Exception:
                candidate.close()
                raise
            _store = candidate
    return _store


def reset_store() -> None:
    global _store
    with _store_lock:
        if _store is not None:
            _store.close()
        _store = None


atexit.register(reset_store)


def _repo_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", ".."))


def _bundles_dir() -> str:
    return os.environ.get("FLOODCUT_REGIONS",
                          os.path.join(_repo_root(), "data", "regions"))


def _default_sqlite_path() -> str:
    return os.path.join(_repo_root(), "data", "floodcut.sqlite")
