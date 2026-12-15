"""STEP 1 — cost and abuse controls.

Unit tests drive the limiter and the daily budget with a fake clock so time is
deterministic. Integration tests replace the app's in-memory guards (held on
app.state) with tiny limits and assert the HTTP behaviour: 429 shape + Retry-After
on the guest POST only, the daily cap degrading to review without an LLM call,
413 on oversized bodies, and the room-length 422.
"""

from datetime import datetime, timedelta, timezone

from app.models import GuestRequestStatus
from app.ratelimit import DailyCallBudget, SlidingWindowRateLimiter


class FakeClock:
    """Monotonic-style fake clock; tests advance it explicitly."""

    def __init__(self, start: float = 1000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# --- limiter unit tests ----------------------------------------------------

def test_minute_window_blocks_then_slides():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(per_minute=3, per_hour=100, clock=clock)

    # Three allowed in the first instant.
    for _ in range(3):
        assert limiter.check("1.2.3.4").allowed

    # Fourth within the minute is blocked, with a positive Retry-After.
    blocked = limiter.check("1.2.3.4")
    assert blocked.allowed is False
    assert blocked.retry_after >= 1

    # Just before the window closes it is still blocked.
    clock.advance(59)
    assert limiter.check("1.2.3.4").allowed is False

    # Once the oldest hit ages past 60s, a slot frees up.
    clock.advance(2)  # now 61s after the first three hits
    assert limiter.check("1.2.3.4").allowed is True


def test_hour_window_independent_of_minute():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(per_minute=100, per_hour=5, clock=clock)

    # Spread 5 hits across the hour, one per minute — under the per-minute cap.
    for _ in range(5):
        assert limiter.check("ip").allowed
        clock.advance(61)

    # The 6th within the hour is blocked by the hourly cap.
    assert limiter.check("ip").allowed is False

    # After the first hit ages out of the hour, room opens again.
    clock.advance(3600)
    assert limiter.check("ip").allowed is True


def test_per_ip_isolation():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(per_minute=1, per_hour=10, clock=clock)

    assert limiter.check("a").allowed is True
    assert limiter.check("a").allowed is False  # a is now limited
    assert limiter.check("b").allowed is True  # b is unaffected


def test_rejected_requests_are_not_counted():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(per_minute=2, per_hour=100, clock=clock)
    assert limiter.check("ip").allowed
    assert limiter.check("ip").allowed
    # Several rejects in a row must not extend the window beyond the 2 accepted.
    for _ in range(5):
        assert limiter.check("ip").allowed is False
    clock.advance(61)
    assert limiter.check("ip").allowed is True


# --- daily budget unit tests ----------------------------------------------

def test_daily_budget_consumes_then_blocks():
    now = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    budget = DailyCallBudget(limit=2, clock=lambda: now)
    assert budget.try_consume() is True
    assert budget.try_consume() is True
    assert budget.try_consume() is False  # cap reached


def test_daily_budget_resets_on_new_utc_date():
    state = {"now": datetime(2026, 12, 15, 23, 59, tzinfo=timezone.utc)}
    budget = DailyCallBudget(limit=1, clock=lambda: state["now"])
    assert budget.try_consume() is True
    assert budget.try_consume() is False
    # Cross into the next UTC day.
    state["now"] = state["now"] + timedelta(minutes=2)
    assert budget.try_consume() is True


def test_daily_budget_zero_limit_always_blocks():
    budget = DailyCallBudget(limit=0)
    assert budget.try_consume() is False


# --- integration: HTTP behaviour -------------------------------------------

def _submit(client, room="101", text="extra towels please"):
    return client.post("/api/guest-requests", json={"room_number": room, "text": text})


def test_guest_post_429_shape_and_header(client, fake_llm):
    fake_llm.response = {"items": [], "unclear": True, "reason": "x"}
    # Tiny limit so the third request is blocked.
    client.app.state.rate_limiter = SlidingWindowRateLimiter(per_minute=2, per_hour=100)

    assert _submit(client).status_code == 201
    assert _submit(client).status_code == 201
    blocked = _submit(client)
    assert blocked.status_code == 429
    assert blocked.json() == {
        "error": "rate_limited",
        "message": "You're sending requests too quickly. Please wait a minute and try again.",
    }
    assert int(blocked.headers["retry-after"]) >= 1


def test_rate_limit_does_not_save_the_blocked_request(client, fake_llm):
    fake_llm.response = {"items": [], "unclear": True, "reason": "x"}
    client.app.state.rate_limiter = SlidingWindowRateLimiter(per_minute=1, per_hour=100)

    assert _submit(client).status_code == 201
    assert _submit(client).status_code == 429
    # Only the one accepted request exists in the inbox.
    inbox = client.get("/api/guest-requests").json()
    assert len(inbox) == 1


def test_other_endpoints_are_not_rate_limited(client):
    # A hard per-minute cap of 1 must not affect GETs or other routes.
    client.app.state.rate_limiter = SlidingWindowRateLimiter(per_minute=1, per_hour=1)
    for _ in range(5):
        assert client.get("/api/rooms").status_code == 200
        assert client.get("/api/health").status_code == 200


def test_daily_budget_degrades_to_review_without_calling_llm(client, fake_llm):
    fake_llm.response = {"items": [{"kind": "task", "title": "x"}], "unclear": False, "reason": None}
    # Force the daily cap to zero so no LLM call is made.
    client.app.state.llm_budget = DailyCallBudget(limit=0)

    res = _submit(client, room="101", text="extra towels")
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == GuestRequestStatus.needs_review.value
    assert body["created_tasks"] == []
    assert body["error"] == "Automatic processing paused: daily limit reached"
    # The LLM was never called.
    assert fake_llm.calls == []


def test_payload_too_large_returns_413(client):
    big = "x" * 40_000  # over the 32 KB cap
    res = client.post("/api/guest-requests", json={"room_number": "101", "text": big})
    assert res.status_code == 413
    assert res.json() == {
        "error": "payload_too_large",
        "message": "The request body is too large.",
    }


def test_room_number_too_long_returns_422(client, fake_llm):
    fake_llm.response = {"items": [], "unclear": True, "reason": "x"}
    res = _submit(client, room="12345678901")  # 11 chars, over the 10 cap
    assert res.status_code == 422
    assert res.json()["error"] == "validation_failed"
