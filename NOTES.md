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

## How I used AI tools

- This backend foundation (structure, models, seed, tests, error handling) was written in
  a pair-programming session with Claude Code, working strictly phase-by-phase against a
  fixed brief. I reviewed and ran everything: the versions in `requirements.txt` are
  pinned from an actual install, and every command's output in the phase report is real.

## What's next (Phase 2)

- Lifecycle endpoints: checkout → dirty + one cleaning task; complete task → ready;
  assign cleaner; room list/detail.
- AI feature: `LLMClient` interface + a fake for tests, parse a guest request into
  tasks/notes, `needs_review` fallback on unclear input or LLM failure (nothing lost).
- Validation + helpful errors on every endpoint.
- Stretch (only if solid): idempotent/out-of-order booking events; arriving-today priority.
