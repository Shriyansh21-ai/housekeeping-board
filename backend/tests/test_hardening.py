"""STEP 2 — production hardening at the API level: baseline security headers on
every response, no CORS, a DB-backed health check that 503s when the database is
unreachable, and the startup seed/reseed behaviour."""

from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import Base, ensure_database_dir, get_db
from app.models import Room
from app.seed import seed_if_empty


# --- security headers / CORS ----------------------------------------------

def test_baseline_security_headers_on_api_json(client):
    r = client.get("/api/rooms")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert r.headers["x-frame-options"] == "DENY"
    # API JSON is not HTML, so it carries no CSP.
    assert "content-security-policy" not in {k.lower() for k in r.headers}


def test_no_cors_headers_even_with_origin(client):
    r = client.get("/api/rooms", headers={"Origin": "https://evil.example"})
    header_keys = {k.lower() for k in r.headers}
    assert "access-control-allow-origin" not in header_keys
    assert "access-control-allow-credentials" not in header_keys


# --- health ----------------------------------------------------------------

def test_health_ok_when_db_answers(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_503_when_db_unavailable(client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError("database is down")

        def close(self):
            pass

    def broken_db():
        yield BrokenSession()

    client.app.dependency_overrides[get_db] = broken_db
    r = client.get("/api/health")
    assert r.status_code == 503
    assert r.json() == {"error": "unavailable", "message": "The service is not ready."}


# --- startup: seed / reseed ------------------------------------------------

def test_ensure_database_dir_creates_missing_parent(tmp_path, monkeypatch):
    import app.db as db_module

    target = tmp_path / "data" / "nested"
    url = f"sqlite:///{target / 'housekeeping.db'}"
    monkeypatch.setattr(db_module.settings, "database_url", url)
    assert not target.exists()
    ensure_database_dir()
    assert target.exists()


def _seed_count(factory) -> int:
    with factory() as db:
        return db.scalar(select(func.count()).select_from(Room))


def test_seed_reseeds_when_empty_and_never_duplicates(tmp_path):
    db_file = tmp_path / "hk.db"
    url = f"sqlite:///{db_file}"

    def build():
        eng = create_engine(url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=eng)
        return eng, sessionmaker(bind=eng, expire_on_commit=False)

    # First boot: seeds the demo board.
    engine, factory = build()
    with factory() as db:
        assert seed_if_empty(db) == 10
    assert _seed_count(factory) == 10

    # Second boot on the SAME db: no-op, no duplicates.
    with factory() as db:
        assert seed_if_empty(db) == 0
    assert _seed_count(factory) == 10

    # Simulate an ephemeral restart: the db file is gone -> reseed from scratch.
    engine.dispose()
    db_file.unlink()
    assert not db_file.exists()
    engine2, factory2 = build()
    with factory2() as db:
        assert seed_if_empty(db) == 10
    assert _seed_count(factory2) == 10
