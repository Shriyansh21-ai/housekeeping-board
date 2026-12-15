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

## Decisions (Phase 4 — full product integration)

- **One service, single origin.** FastAPI now serves the built front end (`frontend/dist`)
  and `/api` on the same port. `app/static.py` mounts `/assets` with a long immutable cache
  and adds a catch-all that returns `index.html` (`no-cache`) for any non-API route, so
  `/requests` and `/guest?room=103` deep-link and hard-refresh. `FRONTEND_DIST_DIR` is
  resolved relative to the repo from the config file's location (not the cwd), so the server
  finds `dist/` whether launched from `backend/` or the repo root. If `dist/` is missing it
  boots API-only and logs one warning — tests and back-end dev never need a build. Unknown
  `/api/*` paths and wrong methods still return the JSON error shape, never HTML. GZip on
  responses over ~500 bytes.
- **Refresh stays poll + focus.** 20s poll while visible + refetch on window focus. No SSE or
  websockets — the board is low-churn and this is simpler and robust. The booking-events test
  confirms the board catches up after a focus/poll without a manual reload.
- **Checkout keeps no confirm and no undo** (restated as a deliberate Phase 4 decision). A
  mis-tap turns a room dirty and creates a cleaning task. The double-tap test proves a rapid
  double-click still creates exactly **one** cleaning task (DB partial unique index + pending
  button). A real build would add an undo toast; out of scope here.
- **Public read endpoints, no auth — known trade-off.** The board, the `/requests` inbox, and
  every `GET /api/*` are unauthenticated, and `/guest` is deliberately public (guests use it).
  Fine for a demo on a single link; a real deployment needs staff auth in front of the board
  and the mutation endpoints. Flagged for Phase 5; I did **not** add auth (explicitly out of
  scope this phase).
- **N+1 removed on `GET /api/rooms`.** `selectinload(Room.tasks).selectinload(Task.assigned_cleaner)`
  serialises the board in 2–3 queries instead of one per room. Regression-tested.
- **Invariants are property-tested.** `test_invariants.py` runs ~200 seeded random operations
  (manual + booking events, with duplicates/stale/invalid ops) and asserts after every step:
  dirty ⇔ exactly one open cleaning task; never more than one; `completed_at` set ⇔ done;
  processed guest-request tasks linked by `guest_request_id`. No violation found.
- **Real-LLM gate is wired but NOT RUN.** I still have no Anthropic API key (it arrives at
  final delivery), so `pytest -m live` self-skips and the real-AI browser journey is NOT DONE.
  I verified against Anthropic's docs that the current small/fast model is `claude-haiku-4-5`
  (there is no `claude-haiku-5-5`), set `LLM_MODEL` explicitly in `.env.example`, confirmed the
  fallback id is valid, and confirmed the SDK call shape (tool use + forced `tool_choice`)
  matches the docs for the pinned `anthropic` version. **No prompt tuning happened** because I
  could not run the model — the before/after log is empty by necessity, and the 6 live prompts
  are written and ready to run once a key exists.
- **Degraded path verified without a key.** With no key the AI feature falls back to staff
  review — guests get the one friendly message, the request shows up in `/requests` with the
  staff reason ("LLM is not configured"), and staff can resolve it. The fresh-clone test (git
  clone, no `.env`) confirmed the whole product builds, boots, seeds, serves the UI, and
  degrades this way.

## Production readiness (Phase 5)

- **Cost & abuse controls on `POST /api/guest-requests`** (the only endpoint that spends
  money). A per-client-IP sliding-window limiter (`RATE_LIMIT_PER_MINUTE=6`,
  `RATE_LIMIT_PER_HOUR=40`) returns `429 {error:"rate_limited"}` + `Retry-After` and does
  **not** save the request. A per-UTC-day LLM budget (`LLM_DAILY_CALL_LIMIT=300`) degrades
  gracefully: over budget, the request is still saved and sent to review with "Automatic
  processing paused: daily limit reached" and **no** LLM call — nothing is lost.
- **In-memory, per-process.** Both the limiter and the daily budget live in process memory.
  They **reset on restart/redeploy** and are **not shared across workers**. We run a single
  uvicorn worker (`--workers 1`), which also suits SQLite, so one process holds all state.
  A horizontally-scaled deploy would need a shared store (Redis) — out of scope here.
- **Client IP** comes from `--proxy-headers --forwarded-allow-ips="*"` so the limiter sees the
  real guest IP behind Render's proxy, not the proxy's. Caveat: `X-Forwarded-For` can be
  spoofed by a determined client, so per-IP limiting is a cost guardrail, not a security
  boundary. Acceptable here — the daily budget is the real spend ceiling, and the worst case
  of a spoofed IP is reaching that cap, which only degrades to review.
- **Body & input bounds.** Request bodies over ~32 KB on `/api` are rejected with `413`
  (Content-Length check) before parsing; `room_number` is capped at 10 chars (`422` beyond),
  guest text stays 1–1000 chars.
- **Security headers** on every response: `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`. A strict
  `Content-Security-Policy` (`default-src 'self'`, no inline scripts) is applied to the SPA
  HTML **only** — not `/docs` or `/redoc`, which load Swagger/ReDoc assets from a CDN. Verified
  in a real browser: zero CSP violations on `/`, `/requests`, `/guest`.
- **No CORS** anywhere (single origin), no wildcard.
- **Health** (`GET /api/health`) runs `SELECT 1`; on a DB failure it returns `503
  {error:"unavailable"}` so an uptime monitor / load balancer can tell "up but not ready"
  from "healthy". Logged at DEBUG so a keep-warm monitor doesn't flood the log.
- **Access logging**: one line per request — method, path (no query string), status, duration.
  Never logs bodies, headers, query strings, guest text, or secrets.
- **Ephemeral SQLite**: the DB lives on the container's ephemeral disk, seeded on startup.
  State resets on restart/redeploy/spin-down. Startup creates the DB directory if missing,
  builds the schema, and reseeds only when the board is empty (no duplication on an existing
  DB). This is a documented demo trade-off: the board resets itself — see README.
- **Known trade-off — public read endpoints, no auth.** The board, `/requests`, the mutation
  endpoints, and `/docs` are all open (the guest page is meant to be public). This is fine for
  a demo link but would need auth in front of the staff surfaces before real use — called out
  in SUBMISSION_NOTE and INTERVIEW_PREP. `/docs` is left available on purpose so reviewers can
  explore the API.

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
- Phase 4 verification was run for real, not described: 55 backend tests, 35 Phase 3 browser
  journeys + 18 Phase 4 checks on the production build, the smoke script, and a from-scratch
  `git clone` with no `.env`. Every count and outcome in `REPORT_PHASE4.md` is copied from an
  actual run. The one thing I could not do is exercise the real model — still no key.

## What's done in Phase 5 / what's still next

Phase 5 containerised the app (multi-stage Docker: Node builds the SPA, Python runs it,
non-root, `$PORT`), added a Render Blueprint (`render.yaml`, free Docker web service, Frankfurt),
and the production hardening documented above (cost/abuse controls, security headers + SPA-only
CSP, DB-backed health, access logging). The model id was confirmed via the Models API
(`claude-haiku-5-5`). Docker is not installed locally, so the first image build happens on Render;
the production start command was verified locally instead (built dist, `$PORT`, fresh DB path, no
`.env`). See `REPORT_PHASE5.md`.

Genuinely next (beyond this submission):

- **Postgres + real migrations** (Alembic) to replace `create_all` + ephemeral SQLite.
- **Auth** on the staff board / `/requests` / mutation endpoints, with a separate public guest surface.
- **Undo on checkout** and **real-time updates** (replace polling).
- **Per-hotel configuration** and **better booking-event reconciliation** (today a check-in on a
  dirty room is ignored — the simple event model doesn't reverse a prior checkout).
- **Shared-store limiter/budget** (Redis) if the app ever needs more than one worker/instance.
