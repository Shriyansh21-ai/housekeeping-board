"""Booking-event processing (stretch): dedup, out-of-order, and the sample set."""

E1 = {"event_id": "e1", "type": "checkout", "room": "101", "occurred_at": "2027-01-10T10:00:00Z"}
E2 = {"event_id": "e2", "type": "checkin", "room": "102", "occurred_at": "2027-01-10T14:00:00Z"}
E3 = {"event_id": "e3", "type": "checkout", "room": "102", "occurred_at": "2027-01-10T09:00:00Z"}
SAMPLE = [E1, E1, E2, E3]  # line 2 duplicate, line 4 arrives late


def _post(client, event):
    return client.post("/api/events", json=event)


def _cleaning_open(room: dict) -> int:
    return sum(1 for t in room["open_tasks"] if t["type"] == "cleaning")


def _expect_sample_end_state(client):
    r101 = client.get("/api/rooms/101").json()
    r102 = client.get("/api/rooms/102").json()
    assert r101["status"] == "dirty"
    assert _cleaning_open(r101) == 1
    assert r102["status"] == "occupied"


def test_sample_events_in_order(client):
    outcomes = [_post(client, e).json()["outcome"] for e in SAMPLE]
    assert outcomes == ["applied", "duplicate", "applied", "stale"]
    _expect_sample_end_state(client)


def test_replaying_all_four_again_changes_nothing(client):
    for e in SAMPLE:
        _post(client, e)
    _expect_sample_end_state(client)

    outcomes = [_post(client, e).json()["outcome"] for e in SAMPLE]
    assert outcomes == ["duplicate", "duplicate", "duplicate", "duplicate"]
    _expect_sample_end_state(client)


def test_different_arrival_order_same_end_state(client):
    # e2 (checkin, 14:00) still precedes e3 (checkout, 09:00) in arrival, so the
    # late older checkout stays stale and 102 remains occupied.
    for e in [E2, E3, E1, E1]:
        _post(client, e)
    _expect_sample_end_state(client)


def test_manual_action_does_not_block_a_later_event(client):
    # Manual actions must not touch last_event_at. Check in room 109 via the UI,
    # then an event with a timestamp BEFORE "now" must still apply — which only
    # holds if the manual check-in left the watermark untouched (null).
    client.post("/api/rooms/109/checkin")  # ready -> occupied
    resp = _post(
        client,
        {
            "event_id": "past-1",
            "type": "checkout",
            "room": "109",
            "occurred_at": "2026-01-01T00:00:00Z",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["outcome"] == "applied"
    assert body["room"]["status"] == "dirty"


def test_naive_datetime_is_422(client):
    resp = _post(
        client,
        {"event_id": "n1", "type": "checkout", "room": "101",
         "occurred_at": "2027-01-10T10:00:00"},  # no timezone
    )
    assert resp.status_code == 422
    assert resp.json()["error"] == "validation_failed"


def test_unknown_room_is_404(client):
    resp = _post(
        client,
        {"event_id": "u1", "type": "checkout", "room": "999",
         "occurred_at": "2027-01-10T10:00:00Z"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"] == "room_not_found"
