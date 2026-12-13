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

## Configuration

Copy `.env.example` to `backend/.env`. All LLM settings are optional; the app boots
fine without them (the AI feature falls back to staff review).

| Variable       | Default                      | Purpose                          |
|----------------|------------------------------|----------------------------------|
| `DATABASE_URL` | `sqlite:///./housekeeping.db`| Database connection (swap for Postgres) |
| `LLM_PROVIDER` | _unset_                      | AI provider (Phase 2)            |
| `LLM_API_KEY`  | _unset_                      | Server-only key, never sent to the client |
| `LLM_MODEL`    | _unset_                      | Model name                       |
