"""In-memory abuse controls for the one endpoint that spends money
(POST /api/guest-requests).

Two independent guards:

- ``SlidingWindowRateLimiter`` — per-client-IP request rate. A client over the
  per-minute or per-hour allowance is rejected with 429 BEFORE anything is saved.
  Only accepted requests are recorded, so the window slides cleanly.

- ``DailyCallBudget`` — a global per-UTC-date cap on real LLM calls. When the cap
  is reached the request is STILL saved and sent to staff review (no LLM call, no
  money spent, nothing lost). Keyed by UTC date so it resets at 00:00 UTC.

Both are in-memory and per-process: they reset on restart and do not share state
across workers. We run a single uvicorn worker, so one process holds all state.
The clock is injectable so tests can drive time deterministically.
"""

import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Callable

_HOUR_SECONDS = 3600
_MINUTE_SECONDS = 60


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    retry_after: int  # seconds to wait before retrying (0 when allowed)


class SlidingWindowRateLimiter:
    """Per-key sliding-window limiter. ``key`` is the client IP.

    Records a timestamp per accepted request and keeps the last hour of them.
    A request is allowed only if, at the moment it arrives, fewer than
    ``per_minute`` requests fall in the trailing 60s AND fewer than ``per_hour``
    fall in the trailing 3600s. Rejected requests are not recorded, so a blocked
    client recovers as soon as its oldest in-window hit ages out.
    """

    def __init__(
        self,
        per_minute: int,
        per_hour: int,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.per_minute = per_minute
        self.per_hour = per_hour
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> RateLimitDecision:
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            # Drop anything older than the hour window.
            while hits and now - hits[0] >= _HOUR_SECONDS:
                hits.popleft()

            minute_hits = [t for t in hits if now - t < _MINUTE_SECONDS]
            if len(minute_hits) >= self.per_minute:
                oldest_in_minute = minute_hits[0]
                retry = int(_MINUTE_SECONDS - (now - oldest_in_minute)) + 1
                return RateLimitDecision(False, max(1, retry))

            if len(hits) >= self.per_hour:
                retry = int(_HOUR_SECONDS - (now - hits[0])) + 1
                return RateLimitDecision(False, max(1, retry))

            hits.append(now)
            return RateLimitDecision(True, 0)


class DailyCallBudget:
    """Global cap on real LLM calls per UTC date. ``try_consume`` reserves one
    call if the day's budget has room, returning True; otherwise False and the
    caller degrades to staff review without calling the LLM."""

    def __init__(
        self,
        limit: int,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self.limit = limit
        self._clock = clock
        self._day: date | None = None
        self._count = 0
        self._lock = threading.Lock()

    def try_consume(self) -> bool:
        with self._lock:
            today = self._clock().date()
            if today != self._day:
                self._day = today
                self._count = 0
            if self._count >= self.limit:
                return False
            self._count += 1
            return True
