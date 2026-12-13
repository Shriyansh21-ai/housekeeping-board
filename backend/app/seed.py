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
