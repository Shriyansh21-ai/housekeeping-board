"""Room and task rules — the single place the lifecycle lives.

Lifecycle: occupied --checkout--> dirty --(cleaning task completed)--> ready.
Each public function runs in one DB transaction and raises AppError subclasses
with specific machine codes; routers stay thin.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.errors import ConflictError, NotFoundError
from app.models import (
    Cleaner,
    Room,
    RoomStatus,
    Task,
    TaskSource,
    TaskStatus,
    TaskType,
    utcnow,
)


def list_rooms(db: Session) -> list[Room]:
    # Arriving-today rooms first (priority stretch), then by room number.
    # Eager-load tasks and each task's cleaner so serialising the board is not
    # N+1 (one query for rooms, one for their tasks, one for the cleaners).
    return list(
        db.scalars(
            select(Room)
            .order_by(Room.arrival_today.desc(), Room.number)
            .options(selectinload(Room.tasks).selectinload(Task.assigned_cleaner))
        )
    )


def get_room(db: Session, number: str) -> Room:
    room = db.get(Room, number)
    if room is None:
        raise NotFoundError(f"Room {number} does not exist.", error="room_not_found")
    return room


def recent_done_tasks(db: Session, number: str, limit: int = 10) -> list[Task]:
    return list(
        db.scalars(
            select(Task)
            .where(Task.room_number == number, Task.status == TaskStatus.done)
            .order_by(Task.completed_at.desc())
            .limit(limit)
        )
    )


def list_cleaners(db: Session) -> list[Cleaner]:
    return list(db.scalars(select(Cleaner).order_by(Cleaner.name)))


def _get_task(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError(f"Task {task_id} does not exist.", error="task_not_found")
    return task


def _add_cleaning_task(room: Room, source: TaskSource = TaskSource.checkout) -> None:
    # Appending via the relationship keeps room.tasks consistent for serialisation.
    room.tasks.append(
        Task(
            room_number=room.number,
            type=TaskType.cleaning,
            title=f"Clean room {room.number}",
            status=TaskStatus.open,
            source=source,
        )
    )


def checkout(db: Session, number: str) -> Room:
    room = get_room(db, number)
    if room.status is not RoomStatus.occupied:
        raise ConflictError(
            f"Room {number} is not occupied, so it cannot be checked out.",
            error="room_not_occupied",
        )
    room.status = RoomStatus.dirty
    # The flag applies to the stay that just ended; clear it for the next guest.
    room.skip_cleaning_today = False
    _add_cleaning_task(room)
    db.commit()
    return room


def checkin(db: Session, number: str) -> Room:
    room = get_room(db, number)
    if room.status is not RoomStatus.ready:
        raise ConflictError(
            f"Room {number} is not ready, so a guest cannot check in.",
            error="room_not_ready",
        )
    room.status = RoomStatus.occupied
    db.commit()
    return room


def complete_task(db: Session, task_id: int) -> Room:
    task = _get_task(db, task_id)
    room = task.room

    if task.status is TaskStatus.done:
        # Idempotent: completing an already-done task is a no-op success.
        return room

    task.status = TaskStatus.done
    task.completed_at = utcnow()
    # Completing the cleaning task is what makes a dirty room ready. A `request`
    # task (towels, etc.) never changes room status.
    if task.type is TaskType.cleaning and room.status is RoomStatus.dirty:
        room.status = RoomStatus.ready
    db.commit()
    return room


def assign_cleaner(db: Session, task_id: int, cleaner_id: int | None) -> Room:
    task = _get_task(db, task_id)
    if task.status is not TaskStatus.open:
        raise ConflictError(
            "This task is already done and cannot be reassigned.",
            error="task_already_done",
        )
    if cleaner_id is not None and db.get(Cleaner, cleaner_id) is None:
        raise NotFoundError(
            f"Cleaner {cleaner_id} does not exist.", error="cleaner_not_found"
        )
    task.assigned_cleaner_id = cleaner_id
    db.commit()
    return task.room
