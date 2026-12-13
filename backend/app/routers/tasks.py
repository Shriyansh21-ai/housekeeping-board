"""Task endpoint. PATCH is the one mutation surface for tasks: assign a cleaner
and/or mark done. It returns the task's room so the board updates in one call."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ValidationFailed
from app.schemas import RoomOut, TaskPatch
from app.services import housekeeping as hk

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.patch("/{task_id}", response_model=RoomOut)
def patch_task(
    task_id: int, patch: TaskPatch, db: Session = Depends(get_db)
) -> RoomOut:
    fields = patch.model_fields_set
    set_cleaner = "assigned_cleaner_id" in fields
    complete = patch.status == "done"
    if not set_cleaner and not complete:
        raise ValidationFailed(
            "Provide assigned_cleaner_id and/or status=done.",
            error="validation_failed",
        )

    room = None
    if set_cleaner:
        room = hk.assign_cleaner(db, task_id, patch.assigned_cleaner_id)
    if complete:
        room = hk.complete_task(db, task_id)
    return RoomOut.of(room)
