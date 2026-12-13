# Phase 1 Report — Foundation of the Back End

## 1. Summary

Built a running, tested FastAPI backend skeleton — no business rules yet. There is a
config layer (env vars, boots fine with no LLM settings), a SQLAlchemy 2.0 data model
(Room, Cleaner, Task, GuestRequest, BookingEvent) with enums stored as strings and all
datetimes timezone-aware UTC, and a SQLite DB layer that enforces foreign keys via a
per-connection pragma registered on the Engine class. A single error shape
(`{"error","message"}`) covers deliberate errors, FastAPI's 422 validation errors, and
404 unknown routes. An idempotent seed creates 10 demo rooms (101–110; 4 occupied, 4
dirty, 2 ready), 4 cleaners, and one open checkout cleaning task per dirty room. Seven
pytest tests pass, the server boots and serves `/api/health` and `/docs`, and restarting
does not re-seed.

## 2. File tree of backend/ (excluding .venv and __pycache__)

```
backend/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── db.py
│   ├── errors.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── seed.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_errors.py
│   ├── test_health.py
│   └── test_seed.py
├── pyproject.toml
└── requirements.txt
```

## 3. Commands I ran and their ACTUAL output

### venv + install (pins taken from the resolved install)

`requirements.txt`:
```
fastapi==0.168.0
uvicorn[standard]==0.56.0
pydantic==2.14.4
pydantic-settings==2.16.4
sqlalchemy==2.1.10
httpx==0.29.0
pytest==9.2.0
```

Created with `python -m venv .venv` (Python 3.13.7) and installed with
`pip install -r requirements.txt`; install completed cleanly.

### `pytest -v`

```
============================= test session starts =============================
platform win32 -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0
rootdir: ...\backend
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0
collected 7 items

tests/test_errors.py::test_unknown_route_returns_standard_error_shape PASSED [ 14%]
tests/test_errors.py::test_invalid_body_returns_standard_error_shape PASSED [ 28%]
tests/test_errors.py::test_foreign_key_is_enforced PASSED                [ 42%]
tests/test_health.py::test_health_returns_ok PASSED                      [ 57%]
tests/test_seed.py::test_seed_creates_ten_rooms_including_core PASSED    [ 71%]
tests/test_seed.py::test_seed_is_idempotent PASSED                       [ 85%]
tests/test_seed.py::test_each_dirty_room_has_exactly_one_open_cleaning_task PASSED [100%]

======================== 7 passed, 1 warning in 0.32s =========================
```

(The 1 warning is a Starlette deprecation notice about the TestClient's httpx backend —
harmless, noted in NOTES.md.)

### Server boot log (first run — seeds)

```
INFO:     Started server process [10740]
INFO:     Waiting for application startup.
INFO:app.seed:seeded 10 rooms
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

### `curl /api/health` and `/docs`

```
$ curl -s http://localhost:8000/api/health
{"status":"ok"}

$ curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/docs
200
```

### Restart — does NOT re-seed (no "seeded" line)

```
INFO:     Started server process [16700]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8001 (Press CTRL+C to quit)
```

### Seeded database listing

```
ROOMS (10 expected)
room floor status    arrival_today
101  1     occupied  False
102  1     occupied  False
103  1     occupied  False
104  1     occupied  True
105  1     dirty     False
106  2     dirty     True
107  2     dirty     False
108  2     dirty     False
109  2     ready     False
110  2     ready     False

OPEN TASKS
id  room  type      status source    title
1   105   cleaning  open   checkout  Clean room 105
2   106   cleaning  open   checkout  Clean room 106
3   107   cleaning  open   checkout  Clean room 107
4   108   cleaning  open   checkout  Clean room 108

COUNTS
  rooms  : 10
  by status: {'dirty': 4, 'occupied': 4, 'ready': 2}
  tasks  : 4
  cleaners: 4
```

## 4. Full contents of models.py, errors.py, seed.py

### models.py

```python
"""SQLAlchemy 2.0 models.

Enums are stored as plain strings (SQLAlchemy's native_enum=False) so the DB stays
simple and portable and values are readable in a raw SQLite dump. All datetimes are
timezone-aware UTC.
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RoomStatus(str, enum.Enum):
    occupied = "occupied"
    dirty = "dirty"
    ready = "ready"


class TaskType(str, enum.Enum):
    cleaning = "cleaning"
    request = "request"


class TaskStatus(str, enum.Enum):
    open = "open"
    done = "done"


class TaskSource(str, enum.Enum):
    checkout = "checkout"
    guest_request = "guest_request"
    staff = "staff"


class GuestRequestStatus(str, enum.Enum):
    processed = "processed"
    needs_review = "needs_review"
    dismissed = "dismissed"


class BookingEventType(str, enum.Enum):
    checkin = "checkin"
    checkout = "checkout"


# Store enums as VARCHAR with a CHECK constraint, not DB-native enums.
def _str_enum(enum_cls: type[enum.Enum]) -> Enum:
    return Enum(enum_cls, native_enum=False, values_callable=lambda e: [m.value for m in e])


class Room(Base):
    __tablename__ = "rooms"

    number: Mapped[str] = mapped_column(String, primary_key=True)
    floor: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[RoomStatus] = mapped_column(_str_enum(RoomStatus), nullable=False)
    skip_cleaning_today: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    arrival_today: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Set later by booking-event processing (stretch goal); nullable until then.
    last_event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tasks: Mapped[list["Task"]] = relationship(back_populates="room")


class Cleaner(Base):
    __tablename__ = "cleaners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    room_number: Mapped[str] = mapped_column(ForeignKey("rooms.number"), nullable=False)
    type: Mapped[TaskType] = mapped_column(_str_enum(TaskType), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[TaskStatus] = mapped_column(_str_enum(TaskStatus), nullable=False, default=TaskStatus.open)
    assigned_cleaner_id: Mapped[int | None] = mapped_column(ForeignKey("cleaners.id"), nullable=True)
    source: Mapped[TaskSource] = mapped_column(_str_enum(TaskSource), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped["Room"] = relationship(back_populates="tasks")
    assigned_cleaner: Mapped["Cleaner | None"] = relationship()

    # The board filters tasks by room and by status constantly; index both.
    __table_args__ = (
        Index("ix_tasks_room_number", "room_number"),
        Index("ix_tasks_status", "status"),
    )


class GuestRequest(Base):
    __tablename__ = "guest_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Nullable: the LLM may not identify the room, leaving it for staff review.
    room_number: Mapped[str | None] = mapped_column(ForeignKey("rooms.number"), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[GuestRequestStatus] = mapped_column(_str_enum(GuestRequestStatus), nullable=False)
    # Raw LLM output / parsed tasks kept verbatim so nothing is silently lost.
    parsed_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class BookingEvent(Base):
    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Deduplicate replayed events on this natural key.
    event_id: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    type: Mapped[BookingEventType] = mapped_column(_str_enum(BookingEventType), nullable=False)
    room_number: Mapped[str] = mapped_column(ForeignKey("rooms.number"), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
```

### errors.py

```python
"""One consistent error shape for the whole API.

Every error response is {"error": "<machine_code>", "message": "<human sentence>"}:
  - NotFoundError    -> 404 (unknown resource)
  - ConflictError    -> 409 (invalid state transition)
  - ValidationFailed -> 422 (bad input)

FastAPI's own request-validation errors are remapped to the same shape so clients
never see two different error formats.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Base for errors we raise deliberately. Carries a machine code + message."""

    status_code: int = 400
    error: str = "error"

    def __init__(self, message: str, *, error: str | None = None):
        super().__init__(message)
        self.message = message
        if error is not None:
            self.error = error


class NotFoundError(AppError):
    status_code = 404
    error = "not_found"


class ConflictError(AppError):
    status_code = 409
    error = "conflict"


class ValidationFailed(AppError):
    status_code = 422
    error = "validation_failed"


def _body(error: str, message: str) -> dict[str, str]:
    return {"error": error, "message": message}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(exc.error, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Surface the first problem in a human sentence; keep the shape stable.
        first = exc.errors()[0] if exc.errors() else None
        if first:
            loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
            message = f"{loc}: {first.get('msg')}" if loc else first.get("msg", "Invalid request.")
        else:
            message = "Invalid request."
        return JSONResponse(status_code=422, content=_body("validation_failed", message))

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Covers 404 unknown route, 405, etc. Map the status to a machine code.
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(status_code=exc.status_code, content=_body(code, message))
```

### seed.py

```python
"""Idempotent seed data: a believable board on first load.

Seeds only when the rooms table is empty, so it is safe to run on every startup
and safe to run twice. Logs "seeded N rooms" only when it actually seeds.
"""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Cleaner,
    Room,
    RoomStatus,
    Task,
    TaskSource,
    TaskStatus,
    TaskType,
)

logger = logging.getLogger("app.seed")

# (number, floor, status, arrival_today). Mix: 4 occupied, 4 dirty, 2 ready.
# 103 stays occupied for the AI demo ("extra towels, skip cleaning today").
_ROOMS = [
    ("101", 1, RoomStatus.occupied, False),
    ("102", 1, RoomStatus.occupied, False),
    ("103", 1, RoomStatus.occupied, False),
    ("104", 1, RoomStatus.occupied, True),
    ("105", 1, RoomStatus.dirty, False),
    ("106", 2, RoomStatus.dirty, True),
    ("107", 2, RoomStatus.dirty, False),
    ("108", 2, RoomStatus.dirty, False),
    ("109", 2, RoomStatus.ready, False),
    ("110", 2, RoomStatus.ready, False),
]

_CLEANERS = ["Maria Garcia", "James Chen", "Aisha Khan", "Tomas Rivera"]


def seed_if_empty(db: Session) -> int:
    """Return the number of rooms seeded (0 if the board already had data)."""
    already = db.scalar(select(Room).limit(1))
    if already is not None:
        return 0

    for name in _CLEANERS:
        db.add(Cleaner(name=name))

    for number, floor, status, arrival_today in _ROOMS:
        db.add(Room(number=number, floor=floor, status=status, arrival_today=arrival_today))
        # Business rule (enforced for real in Phase 2): every dirty room has
        # exactly one open cleaning task originating from a checkout.
        if status is RoomStatus.dirty:
            db.add(
                Task(
                    room_number=number,
                    type=TaskType.cleaning,
                    title=f"Clean room {number}",
                    status=TaskStatus.open,
                    source=TaskSource.checkout,
                )
            )

    db.commit()
    count = len(_ROOMS)
    logger.info("seeded %d rooms", count)
    return count
```

## 5. Data model decisions (one line per table)

- **Room** — board unit; `number` is the PK (natural key, human-meaningful), status enum
  occupied/dirty/ready, plus `skip_cleaning_today`, `arrival_today` (priority stretch),
  `last_event_at` (events stretch).
- **Cleaner** — a person tasks are assigned to; `id` + `name`, nothing more needed.
- **Task** — work on a room; type cleaning/request, status open/done, nullable
  `assigned_cleaner_id`, `source` records origin, indexed on `room_number` and `status`.
- **GuestRequest** — raw guest message + how it was handled; `room_number` nullable (LLM
  may not identify a room), `parsed_result` JSON + `error` text keep everything (nothing lost).
- **BookingEvent** — check-in/checkout feed for the stretch goal; `event_id` UNIQUE for
  dedup, `occurred_at` vs `received_at`, `applied` flag. Table only; no logic yet.

**Things I was unsure about (picked the simplest option, per the stop rules):**
- Which rooms get `arrival_today` — chose 104 (occupied) and 106 (dirty) so the Phase 2
  priority stretch has both an occupied and a dirty example to sort.
- Floor split — 101–105 on floor 1, 106–110 on floor 2 (even, obvious).

## 6. Trade-offs and known gaps (honest)

- **Python 3.13.7, not 3.12.** It's what's installed locally; FastAPI/SQLAlchemy run fine.
  The Phase 5 Dockerfile will pin a specific Python for the hosted runtime.
- **No Alembic migrations.** `create_all` is enough for a single-service demo; a real
  deployment would add migrations. Called out as a gap.
- **`skip_cleaning_today` modelled but not yet used** — exists for the AI "skip cleaning"
  demo; wiring is Phase 2.
- **Seed's "one open cleaning task per dirty room" is done in seed code, not by the
  lifecycle rule** — that rule doesn't exist until Phase 2. The test asserts the invariant
  regardless of how it was produced.
- **TestClient httpx deprecation warning** from Starlette — harmless, surfaced in output.
- **No endpoints beyond `/api/health`** — intentional; all business endpoints are Phase 2.

## 7. Git log and tag

```
050c64f chore: track app package __init__
88348e2 docs: update README and add running NOTES
f150d63 test: health, seed idempotency, error shape, and FK enforcement
105febc feat: add idempotent seed and app factory with /api/health
8611e55 feat: add SQLAlchemy data model and Pydantic read schemas
20b469f feat: add config, db layer with SQLite FK pragma, and error shape
7a47afc chore: pin backend deps and add pytest config
```

Tag `phase-1-done` exists and points at `050c64f` (the final Phase 1 commit).

## 8. Decisions I'd like before Phase 2 (max 3)

1. **LLM provider for real runs** — I'll build against the `LLMClient` interface with a
   fake for tests regardless. For the live demo, do you want Anthropic (Claude), and is
   there a model preference? The app still boots and falls back to staff review with no key.
2. **Guest request room identification** — the sample ("extra towels, skip cleaning today")
   has no room number. For the demo page, should the guest pick/enter their room (room is
   known client-side), or should the LLM try to infer it from free text and fall back to
   `needs_review` when it can't? I lean toward the guest's room being known at submit time,
   with inference as a bonus.
3. **Stretch goals** — attempt booking-events (idempotent/out-of-order) and arriving-today
   priority inside Phase 2 if the core is solid, or defer both until after the front end is
   polished? I lean toward doing events in Phase 2 (the model is ready) and priority in the
   front end.
