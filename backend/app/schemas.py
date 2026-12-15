"""Pydantic v2 schemas: request bodies, response (read) shapes, and the shared
AI `Item` model. Mutating endpoints return RoomOut / GuestRequestOut so the
front end never needs a second fetch.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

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


# --- error shape -----------------------------------------------------------

class ErrorResponse(BaseModel):
    """The single error shape every failure returns."""

    error: str
    message: str


# --- shared AI item --------------------------------------------------------

class Item(BaseModel):
    """One actionable thing extracted from a guest request. Shared by the LLM
    output and the staff resolve body so both go through the same validation.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["task", "skip_cleaning"]
    title: str = Field(min_length=1, max_length=120)


# --- reads -----------------------------------------------------------------

class LLMOutput(BaseModel):
    """The structured object we require back from the LLM. Validated with
    Pydantic even though tool use already constrains the shape."""

    model_config = ConfigDict(extra="forbid")

    items: list[Item] = Field(max_length=5)
    unclear: bool
    reason: str | None = None


class CleanerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TaskOut(BaseModel):
    id: int
    room_number: str
    type: TaskType
    title: str
    status: TaskStatus
    source: TaskSource
    assigned_cleaner: CleanerRead | None
    created_at: datetime
    completed_at: datetime | None
    guest_request_id: int | None

    @classmethod
    def of(cls, task: Task) -> "TaskOut":
        return cls(
            id=task.id,
            room_number=task.room_number,
            type=task.type,
            title=task.title,
            status=task.status,
            source=task.source,
            assigned_cleaner=(
                CleanerRead.model_validate(task.assigned_cleaner)
                if task.assigned_cleaner is not None
                else None
            ),
            created_at=task.created_at,
            completed_at=task.completed_at,
            guest_request_id=task.guest_request_id,
        )


class RoomOut(BaseModel):
    number: str
    floor: int
    status: RoomStatus
    skip_cleaning_today: bool
    arrival_today: bool
    open_tasks: list[TaskOut]

    @classmethod
    def of(cls, room: Room) -> "RoomOut":
        open_tasks = [t for t in room.tasks if t.status == TaskStatus.open]
        open_tasks.sort(key=lambda t: t.created_at)
        return cls(
            number=room.number,
            floor=room.floor,
            status=room.status,
            skip_cleaning_today=room.skip_cleaning_today,
            arrival_today=room.arrival_today,
            open_tasks=[TaskOut.of(t) for t in open_tasks],
        )


class GuestRequestOut(BaseModel):
    id: int
    room_number: str | None
    raw_text: str
    status: GuestRequestStatus
    items: list[Item]
    error: str | None
    created_at: datetime
    created_tasks: list[TaskOut]

    @classmethod
    def of(cls, request: GuestRequest, created_tasks: list[Task]) -> "GuestRequestOut":
        return cls(
            id=request.id,
            room_number=request.room_number,
            raw_text=request.raw_text,
            status=request.status,
            items=_items_from_parsed(request.parsed_result),
            error=request.error,
            created_at=request.created_at,
            created_tasks=[TaskOut.of(t) for t in created_tasks],
        )


class RoomDetail(RoomOut):
    recent_tasks: list[TaskOut]
    guest_requests: list[GuestRequestOut]

    @classmethod
    def of_detail(
        cls,
        room: Room,
        recent_tasks: list[Task],
        guest_requests: list[GuestRequest],
    ) -> "RoomDetail":
        base = RoomOut.of(room)
        return cls(
            **base.model_dump(),
            recent_tasks=[TaskOut.of(t) for t in recent_tasks],
            # created_tasks is only meaningful on a fresh submission; empty here.
            guest_requests=[GuestRequestOut.of(r, []) for r in guest_requests],
        )


def _items_from_parsed(parsed: dict | None) -> list[Item]:
    """Validated items from a processed request, or [] if there weren't any
    (e.g. a needs_review record that stored raw output instead)."""
    if not parsed:
        return []
    raw_items = parsed.get("items")
    if not isinstance(raw_items, list):
        return []
    items: list[Item] = []
    for raw in raw_items:
        try:
            items.append(Item.model_validate(raw))
        except Exception:
            continue
    return items


# --- writes ----------------------------------------------------------------

class GuestRequestCreate(BaseModel):
    room_number: str = Field(min_length=1, max_length=10)
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def _strip(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("text must not be blank")
        return stripped


class TaskPatch(BaseModel):
    """Both fields optional; the router uses model_fields_set to distinguish an
    omitted field from an explicit null. Only "done" is allowed for status."""

    model_config = ConfigDict(extra="forbid")

    assigned_cleaner_id: int | None = None
    status: Literal["done"] | None = None


class ResolveRequest(BaseModel):
    # Required only when the request has no room already; validated in the service.
    room_number: str | None = None
    items: list[Item] = Field(min_length=1, max_length=5)


class EventIn(BaseModel):
    event_id: str
    type: Literal["checkin", "checkout"]
    room: str
    occurred_at: AwareDatetime  # naive datetimes are rejected with 422


class EventOut(BaseModel):
    event_id: str
    outcome: Literal["applied", "duplicate", "stale", "ignored"]
    detail: str
    room: RoomOut
