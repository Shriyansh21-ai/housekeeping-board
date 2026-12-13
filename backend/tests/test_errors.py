"""Error-shape and foreign-key enforcement tests.

The invalid-body case uses a throwaway app with a test-only route defined here,
not in the application code, so production stays free of test scaffolding.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from app.errors import register_error_handlers
from app.models import Task, TaskSource, TaskType


def test_unknown_route_returns_standard_error_shape(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    body = resp.json()
    assert set(body) == {"error", "message"}
    assert body["error"] == "not_found"


def test_invalid_body_returns_standard_error_shape():
    app = FastAPI()
    register_error_handlers(app)

    class Payload(BaseModel):
        name: str

    @app.post("/echo")
    def echo(payload: Payload) -> dict:
        return {"name": payload.name}

    test_client = TestClient(app)
    resp = test_client.post("/echo", json={})  # missing required "name"

    assert resp.status_code == 422
    body = resp.json()
    assert set(body) == {"error", "message"}
    assert body["error"] == "validation_failed"


def test_unexpected_exception_returns_internal_error():
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    def boom() -> dict:
        raise RuntimeError("secret internal detail")

    # raise_server_exceptions=False lets the handler run instead of re-raising.
    test_client = TestClient(app, raise_server_exceptions=False)
    resp = test_client.get("/boom")

    assert resp.status_code == 500
    body = resp.json()
    assert set(body) == {"error", "message"}
    assert body["error"] == "internal_error"
    assert "secret internal detail" not in body["message"]  # internals not leaked


def test_foreign_key_is_enforced(client, session_factory):
    # Inserting a task for a room that does not exist must fail.
    with session_factory() as db:
        db.add(
            Task(
                room_number="999",
                type=TaskType.cleaning,
                title="Clean ghost room",
                source=TaskSource.checkout,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
