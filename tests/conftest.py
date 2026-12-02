"""Explicit temporary storage and a deterministic UTC clock."""

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from shortener.app import create_app
from shortener.database import initialize_database


@dataclass
class MutableClock:
    value: datetime = datetime(2026, 12, 2, 12, tzinfo=UTC)

    def __call__(self):
        return self.value


@pytest.fixture
def clock():
    return MutableClock()


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "synthetic-links.sqlite3"
    initialize_database(path)
    return path


@pytest.fixture
def app(db_path, clock):
    return create_app(db_path, clock=clock)


@pytest.fixture
def client(app):
    with TestClient(app, follow_redirects=False) as test_client:
        yield test_client
