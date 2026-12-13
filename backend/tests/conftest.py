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
from app.llm import get_llm_client


class FakeLLMClient:
    """Controllable stand-in for the LLM. A test sets `.response` to the dict the
    model should "return", or `.error` to an exception it should raise. `.calls`
    records the texts passed in, so a test can assert the LLM was never called."""

    def __init__(self):
        self.response: dict | None = None
        self.error: Exception | None = None
        self.calls: list[str] = []

    def extract(self, text: str) -> dict:
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        assert self.response is not None, "FakeLLMClient.response not set"
        return self.response


@pytest.fixture
def fake_llm():
    return FakeLLMClient()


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
def client(engine, session_factory, fake_llm, monkeypatch):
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
    # Tests drive the AI feature through the fake instead of a real provider.
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    # Entering the context triggers lifespan: init_db() + seed_if_empty().
    with TestClient(app) as test_client:
        yield test_client
