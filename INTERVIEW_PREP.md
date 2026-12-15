# Interview prep

Three parts: a file-by-file map, likely questions with honest answers, and likely
"make a small change" asks with the exact files, approach, and test for each.

---

## 1. Codebase map (one line each)

### Backend (`backend/app/`)
- `config.py` — settings from env vars (DB, optional LLM, rate-limit + budget + body-size).
- `db.py` — SQLAlchemy engine/session, `UTCDateTime` type, SQLite FK pragma, `init_db`, `ensure_database_dir`.
- `models.py` — the five tables (Room, Cleaner, Task, GuestRequest, BookingEvent) + the partial unique index.
- `schemas.py` — Pydantic v2 request/response models, the shared AI `Item`, input bounds.
- `errors.py` — one error shape `{error,message}` + exception handlers, incl. `RateLimited` (429).
- `ratelimit.py` — in-memory per-IP sliding-window limiter + per-UTC-day LLM budget.
- `middleware.py` — body-size limit (413), security headers + SPA-only CSP, access logging.
- `llm.py` — LLM interface: `NullLLMClient`, `AnthropicLLMClient` (tool-use, forced `tool_choice`), the system prompt + tool schema.
- `seed.py` — idempotent demo seed (10 rooms, 4 dirty each with one cleaning task, 4 cleaners).
- `static.py` — single-origin serving: `/assets` immutable, SPA fallback to `index.html`, JSON 404 for unknown `/api`.
- `main.py` — `create_app()`, middleware wiring, DB-backed `/api/health`, startup init+seed.
- `routers/rooms.py` — GET rooms/detail, checkout, checkin.
- `routers/tasks.py` — PATCH task (assign cleaner / mark done).
- `routers/cleaners.py` — GET cleaners.
- `routers/guest_requests.py` — POST (rate-limited, AI) / GET list / resolve / dismiss.
- `routers/events.py` — POST booking event (idempotent, order-tolerant).
- `services/housekeeping.py` — room lifecycle + task rules (the core domain logic).
- `services/guest_requests.py` — the AI pipeline: save-first, budget check, LLM, validate, apply or review.
- `services/events.py` — booking-event dedupe + ordering + apply.

### Frontend (`frontend/src/`)
- `main.tsx` / `App.tsx` / `router.ts` — bootstrap + a tiny hash/path router.
- `pages/BoardPage.tsx`, `RequestsPage.tsx`, `GuestPage.tsx`, `NotFoundPage.tsx`, `StaffShell.tsx` — the routes.
- `components/` — Board, RoomCard, RoomSheet, RoomActions, CleanerPicker, SegmentedTabs, RequestCard/Editor, Sheet, Skeleton, Toast, ErrorBanner, etc.
- `hooks/useRooms.ts`, `useGuestRequests.ts`, `usePolling.ts`, `useMediaQuery.ts` — data + polling + responsive.
- `api/client.ts` — typed fetch wrapper → `ApiError{code,message,status}`; `api/types.ts` mirrors the server shapes.
- `lib/status.ts` (grouping/ordering), `lib/guestResult.ts` (guest result message), `lib/time.ts`.
- `e2e/verify.mjs` (Phase 3 journeys + axe), `verify-phase4.mjs` (prod checks), `csp-check.mjs` (CSP violations).

---

## 2. Likely questions (short, honest answers)

1. **Why SQLite?** No server to run, one file, perfect for a single-service demo. It enforces
   FKs via a per-connection pragma. The trade-off is a single writer / single worker; I'd move
   to Postgres for anything real (via `DATABASE_URL`, already the seam).

2. **Why polling, not websockets?** Simplicity and robustness. The board refetches on an interval
   and on window focus — enough for staff-scale traffic, nothing to keep alive, degrades cleanly.

3. **Why no auth?** Scope. The guest page is meant to be public; the staff surfaces and `/docs`
   are open for the demo. It's the first thing I'd add (auth on staff routes, separate guest surface).

4. **How do booking-event dedupe and ordering work?** Each event has a unique `event_id`
   (replays are dropped), and the room tracks `last_event_at`. An event older than the last
   applied one is `stale` and ignored; a no-op (e.g. checkout of a non-occupied room) is `ignored`.
   So it's idempotent and tolerant of out-of-order delivery.

5. **Why a partial unique index?** To push the core invariant — a room has at most one *open
   cleaning* task — into the database, not just app code. It's a unique index on `room_number`
   with a `WHERE type='cleaning' AND status='open'` clause (works on both SQLite and Postgres),
   so even a double-tap checkout can't create two cleaning tasks.

6. **Why `UTCDateTime`?** SQLite has no timezone support and hands back naive datetimes. The
   custom type requires aware UTC on the way in and re-attaches UTC on the way out, so the whole
   app is unambiguously UTC and the API returns aware timestamps.

7. **How is prompt injection contained?** The guest text is wrapped as untrusted *data* between
   markers; the system prompt says to ignore instructions inside it; the model can only fill a
   constrained tool schema (max 5 items, two kinds); the output is re-validated with Pydantic;
   and the room is taken from the submitted field, never inferred. "Create 50 tasks for every
   room" can't escape those bounds.

8. **What happens when the LLM is down?** The request is saved and committed *before* the call,
   so nothing is lost. Any failure (no key, timeout, API error, unclear output) routes it to the
   staff review inbox with a human reason and zero tasks — never a 500, never a fabricated task.

9. **How does the rate limiter work and what are its limits?** An in-memory per-IP sliding window
   (6/min, 40/hour) on the guest POST only; over limit → 429 + `Retry-After`, request not saved.
   Limits: it's per-process and resets on restart, and IP comes from `X-Forwarded-For` (spoofable),
   so it's a cost guardrail, not a security boundary — the daily LLM budget is the real ceiling.

10. **How would you scale this?** Postgres + migrations; move the limiter/budget to Redis; drop
    the single-worker constraint; add caching and real-time updates; separate the guest and staff
    surfaces behind auth. The single-origin shape and `DATABASE_URL` seam make most of that incremental.

11. **What's untested / weakest?** No live multi-user concurrency at scale; the in-memory limiter
    isn't exercised across processes; and the live-LLM gate depends on account credits. The
    degrade path, lifecycle invariants (randomized property test), and the browser journeys are
    well covered.

12. **Why one service / one origin?** No CORS, one deployable, one URL. FastAPI serves `/api` and
    the built SPA together and falls back to `index.html` for client routes so they deep-link.

---

## 3. Eight "make a small change" asks (files · approach · test)

1. **Add a "Do not disturb" item kind.**
   - Files: `llm.py` (tool schema enum + system prompt), `schemas.py` (`Item.kind` Literal),
     `services/guest_requests.py` (`_apply_items` handling), a room flag in `models.py` if it
     should surface on the board, `frontend` Badge/RoomCard to show it.
   - Approach: add `"do_not_disturb"` alongside `task`/`skip_cleaning`; treat like `skip_cleaning`
     (a room flag) rather than a task.
   - Test: a `test_ai.py` case feeding a DND message → flag set, no task.

2. **Require confirm on checkout.**
   - Files: `frontend/src/components/RoomActions.tsx` (+ a small confirm in `RoomSheet`/`Sheet`).
   - Approach: gate the checkout mutation behind a confirm step in the sheet; no API change.
   - Test: a Playwright step in `verify.mjs` — checkout only fires after confirm.

3. **Filter the board by floor.**
   - Files: `frontend` `SegmentedTabs`/`BoardPage` + `lib/status.ts` (or a new filter), optionally
     a `floor` query param on `GET /api/rooms` in `routers/rooms.py`.
   - Approach: client-side filter first (rooms already carry `floor`); add the query param only if needed.
   - Test: `lib/status.test.ts` for the filter; a Playwright assertion for the control.

4. **Show cleaner workload (open tasks per cleaner).**
   - Files: `routers/cleaners.py` + `services/housekeeping.py` (a count query), `api/types.ts`,
     a small UI in `CleanerPicker`.
   - Approach: add `open_task_count` to the cleaners response via a grouped count.
   - Test: a backend test asserting counts after assigning tasks.

5. **Change the rate limits.**
   - Files: env (`RATE_LIMIT_PER_MINUTE` / `_PER_HOUR`) or `config.py` defaults; `render.yaml` for prod.
   - Approach: they're already env-configurable — just set new values.
   - Test: `test_ratelimit.py` already parametrises tiny limits; add a case if behaviour changes.

6. **Add a room note field.**
   - Files: `models.py` (a `note` column on Room), `schemas.py` (`RoomOut`/detail), `routers/rooms.py`
     (a PATCH or reuse detail), `frontend` RoomSheet.
   - Approach: nullable `note` column; since there are no migrations, document the DB reset, or add
     Alembic if persistence matters.
   - Test: backend test for setting/reading the note.

7. **Sort dirty rooms by wait time.**
   - Files: `services/housekeeping.py` / the rooms query ordering, and/or `lib/status.ts`.
   - Approach: order dirty rooms by the oldest open cleaning task's `created_at` (longest wait first).
   - Test: `lib/status.test.ts` (or a backend ordering test) with seeded timestamps.

8. **Reopen a completed task.**
   - Files: `schemas.py` (`TaskPatch` allow `status:"open"`), `services/housekeeping.py` (reopen
     rule + respect the one-open-cleaning invariant), `routers/tasks.py`.
   - Approach: allow `done → open`; for a cleaning task, guard against violating the partial unique
     index (refuse if another open cleaning task exists).
   - Test: backend test reopening a task, plus one asserting the invariant is still enforced (409/handled).
