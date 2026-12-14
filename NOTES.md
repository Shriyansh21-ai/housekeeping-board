# Notes

Running log of decisions, trade-offs, AI-tool usage, and what's next. This becomes the
submission note, so it stays honest.

## Decisions

- **Stack (fixed up front):** FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite, served as
  one service so there is a single public link. React + Vite + TS + plain CSS front end
  (Phase 3). LLM behind a small interface so tests use a fake (Phase 2).
- **One error shape everywhere:** every failure returns
  `{"error": "<machine_code>", "message": "<human sentence>"}`. FastAPI's own 422
  validation errors and 404 route errors are remapped to this shape so clients only ever
  parse one format. Codes: 404 `not_found`, 409 `conflict`, 422 `validation_failed`.
- **Enums stored as strings** (`native_enum=False`): the DB stays portable and a raw
  SQLite dump is human-readable. Cheap, and avoids DB-native enum migration pain.
- **Idempotent seed:** seeds only when the rooms table is empty, so it is safe on every
  startup and safe to run twice. It logs `seeded N rooms` only when it actually seeds.
- **SQLite foreign keys enforced explicitly:** SQLite ignores FKs unless
  `PRAGMA foreign_keys=ON` is set per connection. We register that on the SQLAlchemy
  `Engine` class, so both the app and the test engines enforce FKs identically.
- **All datetimes are timezone-aware UTC.**

## Data model (one line per table)

- **Room** — the board's unit: `number` (PK), `floor`, `status` (occupied/dirty/ready),
  `skip_cleaning_today`, `arrival_today` (priority stretch), `last_event_at` (events stretch).
- **Cleaner** — a person a task can be assigned to: `id`, `name`.
- **Task** — work on a room: `type` (cleaning/request), `title`, `status` (open/done),
  `assigned_cleaner_id`, `source` (checkout/guest_request/staff), timestamps. Indexed on
  `room_number` and `status` because the board filters by both constantly.
- **GuestRequest** — a raw guest message plus how it was handled: `status`
  (processed/needs_review/dismissed), `parsed_result` (JSON), `error`. `room_number` is
  nullable because the LLM may not identify the room — then it goes to staff review.
- **BookingEvent** — check-in/checkout feed for the stretch goal: `event_id` (UNIQUE for
  dedup), `occurred_at` vs `received_at`, `applied`. Table exists now; logic is Phase 2+.

## Trade-offs

- **Python 3.13, not 3.12.** The brief named 3.12; 3.13.7 is what's installed locally.
  FastAPI/SQLAlchemy run fine on it. The deployment Dockerfile (Phase 5) will pin a
  specific Python so the hosted runtime is explicit regardless of the local one.
- **No Alembic migrations.** `Base.metadata.create_all` is enough for a single-service
  demo with a known schema. A real deployment would add migrations; called out as a gap.
- **`skip_cleaning_today` is modelled but unused in Phase 1.** It exists for the AI demo
  ("please skip cleaning today"); wiring is Phase 2. Kept because it is part of the core
  AI story, not speculative.
- **TestClient httpx deprecation warning.** Starlette warns that its TestClient's httpx
  backend is deprecated. Harmless for now; noted so it isn't a surprise later.

## Decisions (Phase 2)

- **Rules live in services, routers stay thin.** `services/housekeeping.py` owns the room/task
  lifecycle; `services/guest_requests.py` owns the AI flow. Each public function runs in one DB
  transaction and raises typed `AppError`s with specific codes.
- **Specific error codes** (not generic): `room_not_found`/`task_not_found`/`cleaner_not_found`/
  `guest_request_not_found` (404), `room_not_occupied`/`room_not_ready`/`task_already_done`/
  `request_not_pending` (409), `validation_failed` (422), `internal_error` (500, no leaks).
- **Completing a task is idempotent.** Completing an already-done task returns 200 with the
  current state and no side effects — safe for double-taps on a phone.
- **DB-enforced invariant:** a partial unique index guarantees at most one *open cleaning* task
  per room, so the lifecycle rule can't be violated even by a bug or a race.
- **The room for a guest request comes only from the submitted `room_number`** — never inferred
  from text or LLM output (avoids acting on the wrong room).
- **Nothing lost:** the raw request is committed *before* the LLM call. Every failure/ambiguity
  path lands in `needs_review` with a human reason; invalid LLM output is kept verbatim
  (truncated to 2000 chars) in `parsed_result.raw_output`.
- **LLM behind `LLMClient`.** `AnthropicLLMClient` uses tool use with a forced `tool_choice` to
  get structured JSON, which we *still* validate with Pydantic. `NullLLMClient` is used when no
  key is set so the app always works via review. Tests inject a `FakeLLMClient`.
- **Manual actions never touch `rooms.last_event_at`.** Only booking events do. Reason: a grader
  may use the UI and then replay the sample events; manual clicks must not make a later-dated
  event look stale.
- **UTCDateTime everywhere.** SQLite returns naive datetimes; a TypeDecorator normalises every
  datetime to timezone-aware UTC on the way in and out.

## Decisions (Phase 2 stretch — booking events)

- **Dedup on `event_id`**, apply only if `occurred_at` is strictly newer than `room.last_event_at`
  (null = older than everything; exact tie is stale, so first-received wins). Duplicates return
  200 so retries look successful. Effects reuse the manual `checkout`/`checkin` services — one
  source of truth for the lifecycle.
- **Known limitation (by design):** a check-in event on a *dirty* room is `ignored` ("room not
  ready") — we don't fake-complete cleaning. Consequence: event order-independence holds only
  when a room's checkout is processed before its later check-in (as in the sample). A full
  reverse of a room's two events can leave it dirty instead of occupied. Acceptable for the demo;
  a fuller fix would recompute state from the single newest event rather than applying
  incrementally.

## Decisions (Phase 3 — front end)

- **No router library.** A ~50-line hand-written router (`router.ts`) over `location.pathname`
  + `popstate` + `useSyncExternalStore` covers the three routes (`/`, `/requests`, `/guest`).
  No dependency earns its weight for three routes.
- **No confirmation dialogs for room actions** (checkout / mark cleaned / check-in). This keeps
  the primary actions at 1–2 taps on a phone, which is the point of the tool. **Trade-off:
  checkout has no undo** — a mis-tap turns an occupied room dirty and creates a cleaning task.
  Accepted for the demo; a real build would add an undo toast or a soft confirm on checkout only.
- **No optimistic updates.** Every mutation returns the updated `RoomOut`/`GuestRequestOut`;
  buttons show a pending state and the server response replaces local state. Simpler and honest —
  the UI never shows a state the server didn't confirm.
- **Stale-refetch guard.** The 20s poll / focus refetch can finish *after* a mutation. A
  monotonic `mutationVersion` means a fetch that started before a mutation is discarded instead
  of clobbering the newer result. Unit-tested (`useRooms.test.ts`).
- **Guests never see the staff-facing `error`.** `guestResult()` maps every `needs_review`
  outcome to one friendly message regardless of cause; only `processed` reveals the understood
  items. Unit-tested so it can't regress.
- **Colour is reserved for status**, and status is never colour-only: every status has a label
  and an inline-SVG icon. All text/background pairs are verified AA (contrast table in
  `REPORT_PHASE3.md`); the sage "ready" ink was darkened to `#2B7554` to clear 4.5:1 on its tint.
- **vitest bumped to v3** so it shares the single top-level Vite 6 (vitest 2 bundled a nested
  Vite 5, which made `@vitejs/plugin-react` types conflict in `vite.config.ts`).

## How I used AI tools

- This backend (structure, models, seed, lifecycle rules, the AI feature, tests, error
  handling) was written in a pair-programming session with Claude Code, working strictly
  phase-by-phase against a fixed brief. I reviewed and ran everything: the versions in
  `requirements.txt` are pinned from an actual install, and every command's output in the
  phase reports is real.
- For the Anthropic SDK call shape (tool use + forced `tool_choice`, `max_retries`, timeout)
  and the current small/fast model id, I read the official SDK guidance rather than relying on
  memory. **I did not have an Anthropic API key during Phase 2**, so the real
  `AnthropicLLMClient` is written and reviewed but exercised only against the fake; the Null
  fallback and every review path are fully tested, and the live curl run used the no-key path.

## What's next (Phase 2)

- Lifecycle endpoints: checkout → dirty + one cleaning task; complete task → ready;
  assign cleaner; room list/detail.
- AI feature: `LLMClient` interface + a fake for tests, parse a guest request into
  tasks/notes, `needs_review` fallback on unclear input or LLM failure (nothing lost).
- Validation + helpful errors on every endpoint.
- Stretch (only if solid): idempotent/out-of-order booking events; arriving-today priority.
