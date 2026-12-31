"""Never use a developer's configured application database or bundle path in tests."""
import pytest

from floodcut.store import get_store, reset_store


@pytest.fixture(autouse=True)
def isolated_store(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("FLOODCUT_REGIONS", raising=False)
    monkeypatch.setenv("FLOODCUT_DB", ":memory:")
    reset_store()
    yield
    reset_store()


@pytest.fixture
def store():
    return get_store()
