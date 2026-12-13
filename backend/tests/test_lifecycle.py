"""Room/task lifecycle rules, driven through the HTTP API."""

import pytest
from sqlalchemy import func, select

from app.models import Task, TaskSource, TaskStatus, TaskType


def _open_cleaning_count(session_factory, room: str) -> int:
    with session_factory() as db:
        return db.scalar(
            select(func.count())
            .select_from(Task)
            .where(
                Task.room_number == room,
                Task.type == TaskType.cleaning,
                Task.status == TaskStatus.open,
            )
        )


def test_checkout_makes_room_dirty_with_one_cleaning_task(client, session_factory):
    # Set the skip flag so we can prove checkout resets it for the next stay.
    from app.models import Room

    with session_factory() as db:
        db.get(Room, "101").skip_cleaning_today = True
        db.commit()

    resp = client.post("/api/rooms/101/checkout")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "dirty"
    assert body["skip_cleaning_today"] is False  # reset on checkout
    cleaning = [t for t in body["open_tasks"] if t["type"] == "cleaning"]
    assert len(cleaning) == 1
    assert cleaning[0]["source"] == "checkout"
    assert _open_cleaning_count(session_factory, "101") == 1


def test_second_checkout_conflicts_and_keeps_one_task(client, session_factory):
    client.post("/api/rooms/101/checkout")
    resp = client.post("/api/rooms/101/checkout")
    assert resp.status_code == 409
    assert resp.json()["error"] == "room_not_occupied"
    assert _open_cleaning_count(session_factory, "101") == 1


def test_checkout_of_ready_room_conflicts(client):
    resp = client.post("/api/rooms/109/checkout")  # 109 seeded as ready
    assert resp.status_code == 409
    assert resp.json()["error"] == "room_not_occupied"


def test_db_rejects_second_open_cleaning_task(client, session_factory):
    # The partial unique index must forbid a second open cleaning task per room.
    from sqlalchemy.exc import IntegrityError

    with session_factory() as db:
        db.add(
            Task(
                room_number="105",  # already seeded dirty with one open cleaning task
                type=TaskType.cleaning,
                title="Clean room 105 again",
                status=TaskStatus.open,
                source=TaskSource.checkout,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_completing_cleaning_task_makes_room_ready(client, session_factory):
    detail = client.get("/api/rooms/105").json()  # dirty, one open cleaning task
    task_id = detail["open_tasks"][0]["id"]
    resp = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"


def test_completing_request_task_does_not_change_room_status(client, session_factory):
    # Attach a request task to occupied room 102, then complete it.
    with session_factory() as db:
        task = Task(
            room_number="102",
            type=TaskType.request,
            title="Extra towels",
            status=TaskStatus.open,
            source=TaskSource.guest_request,
        )
        db.add(task)
        db.commit()
        task_id = task.id

    resp = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "occupied"  # unchanged


def test_completing_done_task_twice_is_harmless(client):
    detail = client.get("/api/rooms/106").json()
    task_id = detail["open_tasks"][0]["id"]
    first = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    second = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "ready"


def test_assign_unknown_cleaner_is_404(client):
    detail = client.get("/api/rooms/107").json()
    task_id = detail["open_tasks"][0]["id"]
    resp = client.patch(f"/api/tasks/{task_id}", json={"assigned_cleaner_id": 999})
    assert resp.status_code == 404
    assert resp.json()["error"] == "cleaner_not_found"


def test_assign_then_unassign(client):
    detail = client.get("/api/rooms/108").json()
    task_id = detail["open_tasks"][0]["id"]
    cleaner_id = client.get("/api/cleaners").json()[0]["id"]

    assigned = client.patch(f"/api/tasks/{task_id}", json={"assigned_cleaner_id": cleaner_id})
    task = next(t for t in assigned.json()["open_tasks"] if t["id"] == task_id)
    assert task["assigned_cleaner"]["id"] == cleaner_id

    unassigned = client.patch(f"/api/tasks/{task_id}", json={"assigned_cleaner_id": None})
    task = next(t for t in unassigned.json()["open_tasks"] if t["id"] == task_id)
    assert task["assigned_cleaner"] is None


def test_assign_done_task_conflicts(client):
    detail = client.get("/api/rooms/105").json()
    task_id = detail["open_tasks"][0]["id"]
    client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    resp = client.patch(f"/api/tasks/{task_id}", json={"assigned_cleaner_id": 1})
    assert resp.status_code == 409
    assert resp.json()["error"] == "task_already_done"


def test_empty_patch_body_is_422(client):
    detail = client.get("/api/rooms/105").json()
    task_id = detail["open_tasks"][0]["id"]
    resp = client.patch(f"/api/tasks/{task_id}", json={})
    assert resp.status_code == 422
    assert resp.json()["error"] == "validation_failed"


def test_rooms_list_puts_arrival_today_first(client):
    rooms = client.get("/api/rooms").json()
    # 104 and 106 are seeded arrival_today=True; they must lead the list.
    leading = {r["number"] for r in rooms[:2]}
    assert leading == {"104", "106"}
    assert all(rooms[i]["arrival_today"] for i in range(2))
