"""Guest-request handling and the AI feature.

Guarantee: nothing is silently lost or made up. The raw request is saved and
committed BEFORE any LLM call, so a crash or timeout can't drop it. Every
non-success outcome (unknown room, non-occupied room, unclear/empty/invalid
output, timeout, API error, no key) ends in `needs_review` with a human reason —
never a 500, never a fabricated task.
"""

import json
from typing import TYPE_CHECKING

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from app.ratelimit import DailyCallBudget

from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.llm import LLMClient, LLMError
from app.models import (
    GuestRequest,
    GuestRequestStatus,
    Room,
    RoomStatus,
    Task,
    TaskSource,
    TaskStatus,
    TaskType,
)
from app.schemas import Item, LLMOutput

_RAW_OUTPUT_LIMIT = 2000


def list_guest_requests(
    db: Session, status: GuestRequestStatus | None = None, limit: int = 50
) -> list[GuestRequest]:
    stmt = select(GuestRequest).order_by(GuestRequest.created_at.desc()).limit(limit)
    if status is not None:
        stmt = stmt.where(GuestRequest.status == status)
    return list(db.scalars(stmt))


def guest_requests_for_room(db: Session, number: str, limit: int = 10) -> list[GuestRequest]:
    return list(
        db.scalars(
            select(GuestRequest)
            .where(GuestRequest.room_number == number)
            .order_by(GuestRequest.created_at.desc())
            .limit(limit)
        )
    )


def _get_request(db: Session, request_id: int) -> GuestRequest:
    req = db.get(GuestRequest, request_id)
    if req is None:
        raise NotFoundError(
            f"Guest request {request_id} does not exist.",
            error="guest_request_not_found",
        )
    return req


def _apply_items(
    db: Session, room: Room, items: list[Item], req: GuestRequest
) -> list[Task]:
    """Create request tasks and apply skip_cleaning. Caller commits."""
    created: list[Task] = []
    for item in items:
        if item.kind == "skip_cleaning":
            room.skip_cleaning_today = True
        else:
            task = Task(
                room_number=room.number,
                type=TaskType.request,
                title=item.title,
                status=TaskStatus.open,
                source=TaskSource.guest_request,
                guest_request_id=req.id,
            )
            room.tasks.append(task)
            created.append(task)
    return created


def create_guest_request(
    db: Session,
    llm: LLMClient,
    room_number: str,
    text: str,
    budget: "DailyCallBudget | None" = None,
) -> tuple[GuestRequest, list[Task]]:
    room = db.get(Room, room_number)

    # 1. Persist the raw request and COMMIT before touching the LLM. FK forces
    #    room_number to null when the room is unknown; we keep the typed value
    #    in `error` so staff still see what the guest entered.
    req = GuestRequest(
        raw_text=text,
        status=GuestRequestStatus.needs_review,
        room_number=room.number if room is not None else None,
        error=None if room is not None else f"Room '{room_number}' does not exist",
    )
    db.add(req)
    db.commit()

    # 2a. Unknown room: staff follow up. Do not call the LLM.
    if room is None:
        return req, []

    # 2b. Room exists but has no checked-in guest — usually a wrong room number.
    if room.status is not RoomStatus.occupied:
        req.error = f"Room {room.number} has no checked-in guest"
        db.commit()
        return req, []

    # 3. Daily LLM budget. When the day's cap is reached we DO NOT call the LLM;
    #    the request is still saved and sent to staff review, so nothing is lost.
    if budget is not None and not budget.try_consume():
        req.error = "Automatic processing paused: daily limit reached"
        db.commit()
        return req, []

    # 4. Call the LLM (no DB transaction held open across the call).
    try:
        raw = llm.extract(text)
    except LLMError as exc:
        req.error = f"Automatic processing unavailable: {exc}"
        db.commit()
        return req, []

    # 5. Validate. Invalid / non-conforming output is kept verbatim (truncated).
    try:
        output = LLMOutput.model_validate(raw)
    except ValidationError:
        req.parsed_result = {"raw_output": _dump_raw(raw)}
        req.error = "The request could not be understood automatically"
        db.commit()
        return req, []

    # 6. Success requires valid output, unclear false, and at least one item.
    if output.unclear or not output.items:
        req.parsed_result = output.model_dump()
        req.error = output.reason or "The request was unclear and needs review"
        db.commit()
        return req, []

    created = _apply_items(db, room, output.items, req)
    req.parsed_result = output.model_dump()
    req.status = GuestRequestStatus.processed
    req.error = None
    db.commit()
    return req, created


def resolve_guest_request(
    db: Session, request_id: int, room_number: str | None, items: list[Item]
) -> tuple[GuestRequest, list[Task]]:
    req = _get_request(db, request_id)
    if req.status is not GuestRequestStatus.needs_review:
        raise ConflictError(
            "This request is not awaiting review.", error="request_not_pending"
        )

    # Room: use the one already on the request, otherwise staff must supply it.
    if req.room_number is not None:
        room = db.get(Room, req.room_number)
    else:
        if room_number is None:
            raise ValidationFailed(
                "This request has no room; room_number is required.",
                error="validation_failed",
            )
        room = db.get(Room, room_number)
        if room is None:
            raise NotFoundError(
                f"Room {room_number} does not exist.", error="room_not_found"
            )
        req.room_number = room.number

    # Resolving into a non-occupied room is allowed — staff are deciding.
    created = _apply_items(db, room, items, req)
    req.parsed_result = {"items": [i.model_dump() for i in items]}
    req.status = GuestRequestStatus.processed
    req.error = None
    db.commit()
    return req, created


def dismiss_guest_request(db: Session, request_id: int) -> GuestRequest:
    req = _get_request(db, request_id)
    if req.status is not GuestRequestStatus.needs_review:
        raise ConflictError(
            "This request is not awaiting review.", error="request_not_pending"
        )
    # The record is never deleted; it stays visible via GET with status=dismissed.
    req.status = GuestRequestStatus.dismissed
    db.commit()
    return req


def _dump_raw(raw: object) -> str:
    try:
        text = json.dumps(raw, default=str)
    except (TypeError, ValueError):
        text = str(raw)
    return text[:_RAW_OUTPUT_LIMIT]
