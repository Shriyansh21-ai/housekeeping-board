# Housekeeping Board

A small hotel housekeeping product: a mobile-first board of rooms, a Python API, and
one AI feature (a guest request becomes tasks/notes, with a staff review fallback so
nothing is ever silently lost).

Room lifecycle: `occupied` → (guest checks out) → `dirty` → (cleaning task completed) → `ready`.

## Structure

```
housekeeping-board/
├── backend/
│   ├── app/
│   │   ├── config.py     settings from env vars (DB + optional LLM)
│   │   ├── db.py         engine, session, init_db, SQLite FK pragma
│   │   ├── models.py     SQLAlchemy 2.0 tables
│   │   ├── schemas.py    Pydantic v2 read models + error shape
│   │   ├── errors.py     one error shape + exception handlers
│   │   ├── seed.py       idempotent demo seed (10 rooms)
│   │   ├── static.py     single-origin serving: dist/ + SPA fallback
│   │   └── main.py       create_app(), /api/health, gzip, startup init+seed
│   ├── tests/            pytest + FastAPI TestClient
│   ├── requirements.txt  pinned dependencies
│   └── pyproject.toml    pytest config
├── frontend/             (Phase 3) mobile-first board UI
└── .env.example          copy to .env; real keys never committed
```

## Run the whole product (one service)

This is the real shape of the app: **one** FastAPI service serves the built front end
and the `/api` on the same origin (`:8000`). No proxy, no second server.

This is the full sequence from a fresh clone, with no `.env` required (the AI
feature falls back to staff review when no key is configured). The commands work
the same in PowerShell and bash.

```bash
# 1. Build the front end (from frontend/)
cd frontend
npm ci
npm run build

# 2. Install the back end (from backend/)
cd ../backend
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash); .venv/bin/activate on macOS/Linux
#                                    # PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Serve everything from one origin
uvicorn app.main:app --port 8000
```

Open http://localhost:8000 — the board, `/requests`, and `/guest` are all served from
there, and they deep-link and hard-refresh (the server falls back to `index.html` for any
non-API route). The API lives under `/api/*` and `/docs` keeps working.

If `frontend/dist` is missing the server still boots API-only and logs one warning, so
back-end development never needs a build. (For live-reload front-end work, use the
two-terminal dev setup further down.)

## Backend: run it

From `backend/`:

```bash
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash); use .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

uvicorn app.main:app --reload
```

- API: http://localhost:8000/api/health
- Interactive docs: http://localhost:8000/docs

On first startup the database is created and seeded with 10 demo rooms. Seeding is
idempotent — restarting the server never duplicates data.

## Tests

From `backend/` (with the venv active):

```bash
pytest -v           # the default suite (fresh in-memory SQLite per test)
pytest -m live -v   # real-LLM checks — skipped unless LLM_API_KEY is set
```

The default run excludes the `live` tests. They hit the real provider, so they
only run with `pytest -m live` and still self-skip when no key is configured.
A randomized property test (`tests/test_invariants.py`) hammers the room
lifecycle with ~200 seeded operations and asserts the core invariants after
every step.

### Smoke test (against a running server)

`scripts/smoke.py` walks the live product end to end and is safe to run against a
real instance — it checks a room out and back in, so it leaves state as it found
it. Needs `httpx` (already in `requirements.txt`).

```bash
python scripts/smoke.py                         # default http://127.0.0.1:8000
python scripts/smoke.py http://127.0.0.1:8000   # explicit base URL
python scripts/smoke.py --llm                   # also exercise the real AI path
```

It prints PASS/FAIL per step and exits non-zero on any failure.

### Browser end-to-end (Playwright)

From `frontend/` (Chromium is installed with the dev dependencies):

```bash
# Against the two-terminal dev setup (Vite on :5173, API on :8000) — the default:
npm run test:e2e

# Against the single-origin production build on :8000 (build first, fresh DB):
E2E_BASE_URL=http://127.0.0.1:8000 npm run test:e2e        # Phase 3 journeys
E2E_BASE_URL=http://127.0.0.1:8000 npm run test:e2e:prod   # Phase 4 prod checks
```

Both harnesses save screenshots to `docs/screenshots/`.

## Frontend: run it

The front end is a Vite + React + TypeScript SPA (mobile-first). It talks to the API via a
dev proxy, so run the back end first, then the front end.

```bash
# Terminal 1 — back end on :8000 (from backend/, venv active)
uvicorn app.main:app --reload

# Terminal 2 — front end on :5173 (from frontend/)
npm install
npm run dev
```

Then open http://localhost:5173. Vite proxies `/api/*` to `http://127.0.0.1:8000`, so there
is no CORS setup. Routes:

- `/` — staff board (rooms grouped by status)
- `/requests` — staff review inbox
- `/guest` — guest request page (`/guest?room=103` prefills the room)

Other scripts (from `frontend/`): `npm run build`, `npm run preview`, `npm test`,
`npm run typecheck`.

To see the no-LLM-key review fallback end to end, start the back end on a fresh database
(`rm backend/housekeeping.db`) with no `LLM_PROVIDER` set, then submit a guest request.

## Configuration

Copy `.env.example` to `backend/.env`. All LLM settings are optional; the app boots
fine without them (the AI feature falls back to staff review).

| Variable              | Default                      | Purpose                          |
|-----------------------|------------------------------|----------------------------------|
| `DATABASE_URL`        | `sqlite:///./housekeeping.db`| Database connection (swap for Postgres) |
| `FRONTEND_DIST_DIR`   | `<repo>/frontend/dist`       | Built SPA to serve at the same origin; resolved relative to the repo. Missing → API-only + one warning |
| `LLM_PROVIDER`        | _unset_                      | `anthropic` to enable the real LLM; unset falls back to staff review |
| `LLM_API_KEY`         | _unset_                      | Server-only key, never sent to the client |
| `LLM_MODEL`           | _unset_                      | Model id (e.g. `claude-haiku-4-5`) |
| `LLM_TIMEOUT_SECONDS` | `10`                         | Per-request LLM timeout          |

## API

All responses use one error shape: `{"error": "<machine_code>", "message": "<sentence>"}`.
Every mutating endpoint returns the updated `RoomOut` (or `GuestRequestOut`) so the board
updates without a second fetch.

| Method | Path | Success | Summary / errors |
|--------|------|---------|------------------|
| GET  | `/api/health` | 200 | `{"status":"ok"}` |
| GET  | `/api/rooms` | 200 | List of rooms, arriving-today first then by number |
| GET  | `/api/rooms/{number}` | 200 | Room detail + last 10 done tasks + last 10 guest requests. 404 `room_not_found` |
| POST | `/api/rooms/{number}/checkout` | 200 | occupied → dirty + one cleaning task; resets skip flag. 409 `room_not_occupied` |
| POST | `/api/rooms/{number}/checkin` | 200 | ready → occupied (demo/tests). 409 `room_not_ready` |
| GET  | `/api/cleaners` | 200 | `[{id, name}]` |
| PATCH | `/api/tasks/{id}` | 200 | Body `{assigned_cleaner_id?, status?:"done"}`; ≥1 field (422). Returns the task's room. 404 `task_not_found`/`cleaner_not_found`, 409 `task_already_done` |
| POST | `/api/guest-requests` | 201 | Body `{room_number, text}` (1–1000 chars). Runs the AI feature; always returns a record |
| GET  | `/api/guest-requests?status=` | 200 | Newest first, limit 50; optional status filter |
| POST | `/api/guest-requests/{id}/resolve` | 200 | Body `{room_number?, items[1..5]}`. 409 `request_not_pending` |
| POST | `/api/guest-requests/{id}/dismiss` | 200 | 409 `request_not_pending` |
| POST | `/api/events` | 200 | Booking event `{event_id, type, room, occurred_at}`; idempotent + order-tolerant. Outcome `applied`/`duplicate`/`stale`/`ignored` |

Everything that is not `/api/*`, `/docs`, `/redoc`, or `/openapi.json` is served by
the single-origin front end: `/assets/*` as immutable cached build output, and any
other path falls back to `index.html` (HTTP 200) so client routes deep-link and
hard-refresh. Unknown `/api/*` paths and wrong methods still return the JSON error
shape (404/405), never HTML.

**AI feature.** A guest request is saved (status `needs_review`) and committed before any LLM
call, so nothing is lost on a crash or timeout. The room comes only from the submitted
`room_number` — never inferred. Unknown room, non-occupied room, unclear/empty/invalid output,
timeout, API error, or no key all end in `needs_review` with a human reason and no tasks. A
clear request becomes `request` tasks and/or a `skip_cleaning` flag and is marked `processed`.
Staff can `resolve` (turn into tasks) or `dismiss` a reviewed request; nothing is deleted.

## Note on migrations

There are no migrations (by design, for a single-service demo). If you change the models,
delete `backend/housekeeping.db` and restart — the app recreates and reseeds it.
