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
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime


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
    last_event_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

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
    # Traces a task back to the guest message that produced it (null otherwise).
    guest_request_id: Mapped[int | None] = mapped_column(ForeignKey("guest_requests.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    room: Mapped["Room"] = relationship(back_populates="tasks")
    assigned_cleaner: Mapped["Cleaner | None"] = relationship()

    __table_args__ = (
        # The board filters tasks by room and by status constantly; index both.
        Index("ix_tasks_room_number", "room_number"),
        Index("ix_tasks_status", "status"),
        # Enforce the lifecycle invariant in the DB: a room can have at most one
        # OPEN cleaning task. Partial unique index on both SQLite and Postgres.
        Index(
            "uq_one_open_cleaning_per_room",
            "room_number",
            unique=True,
            sqlite_where=text("type = 'cleaning' AND status = 'open'"),
            postgresql_where=text("type = 'cleaning' AND status = 'open'"),
        ),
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
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class BookingEvent(Base):
    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Deduplicate replayed events on this natural key.
    event_id: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    type: Mapped[BookingEventType] = mapped_column(_str_enum(BookingEventType), nullable=False)
    room_number: Mapped[str] = mapped_column(ForeignKey("rooms.number"), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
