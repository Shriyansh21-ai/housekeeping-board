"""Booking-events endpoint (stretch). Accepts check-in/checkout events that may
arrive twice or out of order and always returns 200 with the outcome."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import EventIn, EventOut, RoomOut
from app.services import events as ev

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("", response_model=EventOut)
def post_event(body: EventIn, db: Session = Depends(get_db)) -> EventOut:
    outcome, detail, room = ev.apply_event(
        db, body.event_id, body.type, body.room, body.occurred_at
    )
    return EventOut(
        event_id=body.event_id, outcome=outcome, detail=detail, room=RoomOut.of(room)
    )
