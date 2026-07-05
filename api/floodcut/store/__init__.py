"""Store factory. DATABASE_URL set -> PostGISStore (production); else LocalStore."""
from __future__ import annotations

import os

from .base import Store
from .local import LocalStore

_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        url = os.environ.get("DATABASE_URL")
        if url:
            from .postgis import PostGISStore
            _store = PostGISStore(url)
        else:
            _store = LocalStore(os.environ.get("FLOODCUT_DB",
                                               _default_sqlite_path()))
        _store.seed_from_bundles(_bundles_dir())
    return _store


def reset_store() -> None:
    global _store
    _store = None


def _repo_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", ".."))


def _bundles_dir() -> str:
    return os.environ.get("FLOODCUT_REGIONS",
                          os.path.join(_repo_root(), "data", "regions"))


def _default_sqlite_path() -> str:
    return os.path.join(_repo_root(), "data", "floodcut.sqlite")
