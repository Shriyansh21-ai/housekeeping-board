"""Test fixtures: a fresh in-memory SQLite database per test.

We swap the app's module-level engine/SessionLocal for an in-memory engine using a
StaticPool (so every connection shares the same in-memory DB), then build the app.
The FK pragma registered in app.db applies to this engine too, so foreign keys are
enforced in tests exactly as in production.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.db as db_module
import app.main as main_module
from app.db import get_db


@pytest.fixture
def engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def client(engine, session_factory, monkeypatch):
    # Point every place the app reaches for the DB at the in-memory engine.
    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", session_factory)
    monkeypatch.setattr(main_module, "SessionLocal", session_factory)

    app = main_module.create_app()

    def _get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db

    # Entering the context triggers lifespan: init_db() + seed_if_empty().
    with TestClient(app) as test_client:
        yield test_client
