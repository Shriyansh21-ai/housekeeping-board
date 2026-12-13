"""Pydantic v2 response (read) models. Only the shapes used in Phase 1 live here;
write/request schemas arrive with the endpoints that need them in Phase 2.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import (
    GuestRequestStatus,
    RoomStatus,
    TaskSource,
    TaskStatus,
    TaskType,
)


class ErrorResponse(BaseModel):
    """The single error shape every failure returns."""

    error: str
    message: str


class CleanerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_number: str
    type: TaskType
    title: str
    status: TaskStatus
    assigned_cleaner_id: int | None
    source: TaskSource
    created_at: datetime
    completed_at: datetime | None


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: str
    floor: int
    status: RoomStatus
    skip_cleaning_today: bool
    arrival_today: bool
    last_event_at: datetime | None


class GuestRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_number: str | None
    raw_text: str
    status: GuestRequestStatus
    parsed_result: dict | None
    error: str | None
    created_at: datetime
