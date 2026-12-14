"""Regression guard for the GET /api/rooms N+1.

With selectinload the board loads in a constant handful of queries (rooms, then
their tasks, then the cleaners) regardless of how many rooms there are. Before the
fix it issued one query per room for tasks and another per task for the cleaner.
"""

from sqlalchemy import event


def test_list_rooms_is_not_n_plus_one(client, engine):
    statements: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def _record(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    try:
        resp = client.get("/api/rooms")
    finally:
        event.remove(engine, "before_cursor_execute", _record)

    assert resp.status_code == 200
    rooms = resp.json()
    assert len(rooms) == 10  # the seeded board
    # Constant, small query count — not O(rooms) or O(tasks).
    assert len(statements) <= 5, (len(statements), statements)
