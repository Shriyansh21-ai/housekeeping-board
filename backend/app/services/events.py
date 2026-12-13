"""Booking-event processing (stretch goal): idempotent and order-tolerant.

Events can arrive twice or out of order. We dedupe on event_id, apply an event
only if it is strictly newer than the room's last applied event, and reuse the
same checkout/checkin rules as the manual endpoints so there is one source of
truth for the lifecycle.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BookingEvent, BookingEventType, Room, RoomStatus
from app.services import housekeeping as hk

# outcome ∈ {"applied", "duplicate", "stale", "ignored"}


def apply_event(
    db: Session, event_id: str, type_: str, room_number: str, occurred_at: datetime
) -> tuple[str, str, Room]:
    # Unknown room is a client error, before anything is stored.
    room = hk.get_room(db, room_number)

    # Duplicate: a retry must look successful but change nothing.
    existing = db.scalar(
        select(BookingEvent).where(BookingEvent.event_id == event_id)
    )
    if existing is not None:
        return "duplicate", "Event already processed.", room

    event = BookingEvent(
        event_id=event_id,
        type=BookingEventType(type_),
        room_number=room_number,
        occurred_at=occurred_at,
    )
    db.add(event)

    # Ordering: apply only if strictly newer than the last applied event.
    # A null last_event_at counts as older than everything; an exact tie is
    # stale, so the first-received event at a timestamp wins.
    if room.last_event_at is not None and occurred_at <= room.last_event_at:
        db.commit()
        return "stale", "Older than the last applied event; ignored.", room

    outcome, detail = _apply_effect(db, room, event.type)

    if outcome == "applied":
        # Reloaded via hk.*, which committed; stamp the watermark and the flag.
        room.last_event_at = occurred_at
        event.applied = True
    db.commit()
    return outcome, detail, room


def _apply_effect(db: Session, room: Room, type_: BookingEventType) -> tuple[str, str]:
    """Reuse the manual lifecycle rules. Returns (outcome, detail)."""
    if type_ is BookingEventType.checkout:
        if room.status is RoomStatus.occupied:
            hk.checkout(db, room.number)
            return "applied", "Room checked out; marked dirty with a cleaning task."
        # Already not occupied — state is consistent; don't create a second task.
        return "ignored", "Room was not occupied; nothing to do."

    # checkin
    if room.status is RoomStatus.ready:
        hk.checkin(db, room.number)
        return "applied", "Room checked in; marked occupied."
    if room.status is RoomStatus.occupied:
        return "applied", "Room already occupied."
    # Dirty: we do not fake-complete cleaning just to satisfy a check-in.
    return "ignored", "Room not ready; check-in not applied."
