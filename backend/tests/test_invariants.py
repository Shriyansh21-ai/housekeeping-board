"""Property test: hammer the lifecycle with random operations and assert the core
invariants after EVERY step.

A seeded RNG drives ~200 steps mixing manual checkout / checkin / assign /
complete-task and booking events (in random order, with duplicate and stale
events and plenty of now-invalid operations). Invalid operations are expected to
raise AppError and are swallowed — what matters is that the invariants below
never break, whatever order things happen in:

  1. a room is `dirty` iff it has exactly one open cleaning task;
  2. no room has more than one open cleaning task (ever);
  3. every done task has a completed_at; every open task has none;
  4. a processed guest request's created tasks are linked by guest_request_id
     (exactly one request task per `task` item in its parsed result).
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.errors import AppError
from app.models import (
    Cleaner,
    GuestRequest,
    GuestRequestStatus,
    Room,
    RoomStatus,
    Task,
    TaskStatus,
    TaskType,
)
from app.seed import seed_if_empty
from app.services import events as ev
from app.services import guest_requests as gr
from app.services import housekeeping as hk


class _OneTaskLLM:
    """Deterministic fake: every message yields a single towels task (no skip)."""

    def extract(self, text: str) -> dict:
        return {
            "items": [{"kind": "task", "title": "Bring extra towels"}],
            "unclear": False,
            "reason": None,
        }


def _check_invariants(db) -> None:
    rooms = list(db.scalars(select(Room)))
    for room in rooms:
        open_cleaning = db.scalar(
            select(func.count())
            .select_from(Task)
            .where(
                Task.room_number == room.number,
                Task.type == TaskType.cleaning,
                Task.status == TaskStatus.open,
            )
        )
        # (1) + (2): dirty <=> exactly one open cleaning task; never more than one.
        assert open_cleaning <= 1, (room.number, open_cleaning)
        if room.status is RoomStatus.dirty:
            assert open_cleaning == 1, f"dirty room {room.number} has {open_cleaning} open cleaning tasks"
        else:
            assert open_cleaning == 0, f"{room.status} room {room.number} has an open cleaning task"

    # (3): completed_at is set iff the task is done.
    for task in db.scalars(select(Task)):
        if task.status is TaskStatus.done:
            assert task.completed_at is not None, f"done task {task.id} has null completed_at"
        else:
            assert task.completed_at is None, f"open task {task.id} has a completed_at"

    # (4): a processed guest request's `task` items are each linked back by id.
    for req in db.scalars(
        select(GuestRequest).where(GuestRequest.status == GuestRequestStatus.processed)
    ):
        parsed = req.parsed_result or {}
        task_items = [i for i in parsed.get("items", []) if i.get("kind") == "task"]
        linked = db.scalar(
            select(func.count()).select_from(Task).where(Task.guest_request_id == req.id)
        )
        assert linked == len(task_items), (req.id, linked, len(task_items))


def test_lifecycle_invariants_hold_under_random_operations():
    import random

    rng = random.Random(1234)  # seeded: the run is reproducible

    # Own the engine here so the whole sequence shares one session.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    seed_if_empty(db)

    rooms = [r.number for r in db.scalars(select(Room))]
    cleaners = [c.id for c in db.scalars(select(Cleaner))]
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    event_ids: list[str] = []
    llm = _OneTaskLLM()

    _check_invariants(db)  # the seed itself must be consistent

    for step in range(200):
        op = rng.choice(
            ["checkout", "checkin", "complete", "assign", "event", "guest"]
        )
        try:
            if op == "checkout":
                hk.checkout(db, rng.choice(rooms))
            elif op == "checkin":
                hk.checkin(db, rng.choice(rooms))
            elif op == "complete":
                tasks = list(db.scalars(select(Task)))
                if tasks:
                    hk.complete_task(db, rng.choice(tasks).id)
            elif op == "assign":
                open_tasks = list(
                    db.scalars(select(Task).where(Task.status == TaskStatus.open))
                )
                if open_tasks:
                    cleaner = rng.choice(cleaners + [None])
                    hk.assign_cleaner(db, rng.choice(open_tasks).id, cleaner)
            elif op == "event":
                # Mix fresh / duplicate ids and in-order / stale timestamps.
                reuse = event_ids and rng.random() < 0.3
                event_id = rng.choice(event_ids) if reuse else f"evt-{step}"
                if not reuse:
                    event_ids.append(event_id)
                occurred = base + timedelta(minutes=rng.randint(-120, 120))
                ev.apply_event(
                    db,
                    event_id,
                    rng.choice(["checkin", "checkout"]),
                    rng.choice(rooms),
                    occurred,
                )
            elif op == "guest":
                gr.create_guest_request(db, llm, rng.choice(rooms), "please bring towels")
        except AppError:
            # Invalid / stale / duplicate operations are expected to be rejected;
            # the point is that a rejected op leaves the invariants intact.
            db.rollback()

        _check_invariants(db)

    db.close()
