"""Shared test fixtures.

Every test runs against a throwaway in-memory SQLite database, so the suite
needs no MySQL server and no test can see another's rows.
"""

import os

os.environ.setdefault("DB_CREATE_TABLES", "false")
os.environ.setdefault("SEED_SAMPLE_DATA", "false")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("ENVIRONMENT", "test")

# No outbound calls from the suite. Road routing falls back to the internal
# graph, which is deterministic and needs no network - tests that depended on a
# public routing service would be slow and would fail when it was busy.
os.environ.setdefault("ROUTING_ENABLED", "false")
os.environ.setdefault("GEOCODING_PROVIDER", "nominatim")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.database import get_db
from app.main import create_app
from app.models import Base


@pytest.fixture
def engine():
    """A fresh in-memory database per test.

    `StaticPool` keeps every connection pointed at the same in-memory database;
    without it each connection would get its own empty one.
    """
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    yield test_engine
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def db(engine) -> Session:
    """A session bound to the per-test database."""
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(engine, db) -> TestClient:
    """An HTTP client whose requests use the test database.

    Table creation and seeding are disabled so a test's own fixtures are the
    only rows present.
    """
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
