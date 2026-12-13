"""FastAPI application factory.

Phase 1 exposes only GET /api/health. On startup we create the schema and seed a
demo board if the database is empty. Business endpoints arrive in Phase 2.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import SessionLocal, init_db
from app.errors import register_error_handlers
from app.routers import cleaners, events, guest_requests, rooms, tasks
from app.seed import seed_if_empty

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Housekeeping Board API", lifespan=lifespan)
    register_error_handlers(app)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(rooms.router)
    app.include_router(tasks.router)
    app.include_router(cleaners.router)
    app.include_router(guest_requests.router)
    app.include_router(events.router)

    return app


app = create_app()
