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
│   │   └── main.py       create_app(), /api/health, startup init+seed
│   ├── tests/            pytest + FastAPI TestClient
│   ├── requirements.txt  pinned dependencies
│   └── pyproject.toml    pytest config
├── frontend/             (Phase 3) mobile-first board UI
└── .env.example          copy to .env; real keys never committed
```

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
pytest -v
```

Tests use a fresh in-memory SQLite database per test.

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

**AI feature.** A guest request is saved (status `needs_review`) and committed before any LLM
call, so nothing is lost on a crash or timeout. The room comes only from the submitted
`room_number` — never inferred. Unknown room, non-occupied room, unclear/empty/invalid output,
timeout, API error, or no key all end in `needs_review` with a human reason and no tasks. A
clear request becomes `request` tasks and/or a `skip_cleaning` flag and is marked `processed`.
Staff can `resolve` (turn into tasks) or `dismiss` a reviewed request; nothing is deleted.

## Note on migrations

There are no migrations (by design, for a single-service demo). If you change the models,
delete `backend/housekeeping.db` and restart — the app recreates and reseeds it.
