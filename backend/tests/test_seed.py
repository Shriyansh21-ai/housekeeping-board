from sqlalchemy import func, select

from app.models import Room, RoomStatus, Task, TaskStatus, TaskType
from app.seed import seed_if_empty


def test_seed_creates_ten_rooms_including_core(client, session_factory):
    with session_factory() as db:
        rooms = db.scalars(select(Room)).all()
        numbers = {r.number for r in rooms}

    assert len(rooms) == 10
    assert {"101", "102", "103"} <= numbers


def test_seed_is_idempotent(client, session_factory):
    with session_factory() as db:
        rooms_before = db.scalar(select(func.count()).select_from(Room))
        tasks_before = db.scalar(select(func.count()).select_from(Task))

        # Running seed a second time must create nothing.
        seeded = seed_if_empty(db)

        rooms_after = db.scalar(select(func.count()).select_from(Room))
        tasks_after = db.scalar(select(func.count()).select_from(Task))

    assert seeded == 0
    assert rooms_after == rooms_before == 10
    assert tasks_after == tasks_before


def test_each_dirty_room_has_exactly_one_open_cleaning_task(client, session_factory):
    with session_factory() as db:
        dirty_rooms = db.scalars(
            select(Room).where(Room.status == RoomStatus.dirty)
        ).all()
        assert dirty_rooms, "expected some dirty rooms in the seed"

        for room in dirty_rooms:
            tasks = db.scalars(
                select(Task).where(
                    Task.room_number == room.number,
                    Task.type == TaskType.cleaning,
                    Task.status == TaskStatus.open,
                )
            ).all()
            assert len(tasks) == 1, f"room {room.number} should have one open cleaning task"
