"""FastAPI application factory.

One service serves both the JSON API under /api and the built front end (see
app.static). On startup we create the schema and seed a demo board if the database
is empty.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.gzip import GZipMiddleware

from app.db import SessionLocal, init_db
from app.errors import register_error_handlers
from app.routers import cleaners, events, guest_requests, rooms, tasks
from app.seed import seed_if_empty
from app.static import mount_spa

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Housekeeping Board API", lifespan=lifespan)
    # Compress sizeable responses (room lists, the JS/CSS bundle). Tiny responses
    # are left alone so we don't pay compression cost for no gain.
    app.add_middleware(GZipMiddleware, minimum_size=500)
    register_error_handlers(app)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(rooms.router)
    app.include_router(tasks.router)
    app.include_router(cleaners.router)
    app.include_router(guest_requests.router)
    app.include_router(events.router)

    # Static front end + SPA fallback LAST, so /api/* and docs win over the catch-all.
    mount_spa(app)

    return app


app = create_app()
