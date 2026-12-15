"""Database engine, session factory, and schema initialisation.

SQLite does NOT enforce foreign keys unless `PRAGMA foreign_keys=ON` is issued on
every connection, so we wire that up via an engine event below. Other databases
(e.g. Postgres via DATABASE_URL) enforce them by default and ignore the pragma.
"""

import sqlite3
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import settings


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """A DateTime that is always timezone-aware UTC in Python.

    SQLite has no native tz support and returns naive datetimes, so we normalise
    on both sides: on the way in we require an aware value and convert to UTC; on
    the way out we attach UTC when the driver handed us a naive value.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("expected a timezone-aware datetime, got a naive one")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def _make_engine(url: str) -> Engine:
    # check_same_thread=False lets the dev server's threads share a SQLite connection.
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    # SQLite only enforces foreign keys when this pragma is set per connection.
    # The isinstance check makes this a guaranteed no-op for other drivers
    # (e.g. a Postgres psycopg connection is not a sqlite3.Connection).
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def ensure_database_dir() -> None:
    """For a file-backed SQLite URL, create the parent directory if missing.

    In production the DB lives at an absolute path on the container's disk
    (e.g. sqlite:////app/data/housekeeping.db); the directory may not exist on a
    fresh container. No-op for in-memory SQLite and non-SQLite URLs.
    """
    url = settings.database_url
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return
    path = url[len(prefix):]
    if not path or path == ":memory:":
        return
    parent = Path(path).parent
    if str(parent) not in ("", ".") and not parent.exists():
        parent.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    # Import models so they register on Base.metadata before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
