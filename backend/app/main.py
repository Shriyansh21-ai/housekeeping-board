"""FastAPI application factory.

One service serves both the JSON API under /api and the built front end (see
app.static). On startup we create the schema and seed a demo board if the database
is empty.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse

from app.config import settings
from app.db import SessionLocal, ensure_database_dir, get_db, init_db
from app.errors import register_error_handlers
from app.middleware import (
    AccessLogMiddleware,
    BodySizeLimitMiddleware,
    SecurityHeadersMiddleware,
)
from app.ratelimit import DailyCallBudget, SlidingWindowRateLimiter
from app.routers import cleaners, events, guest_requests, rooms, tasks
from app.seed import seed_if_empty
from app.static import mount_spa

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Create the DB directory if missing, build the schema, and seed a demo board
    # when the DB is empty. A restart with the DB file gone reseeds; an existing
    # DB is left untouched (seed_if_empty is a no-op when rooms exist).
    ensure_database_dir()
    init_db()
    with SessionLocal() as db:
        seeded = seed_if_empty(db)
    logger.info(
        "Startup: database ready (%s)",
        f"seeded {seeded} rooms" if seeded else "existing data kept",
    )
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Housekeeping Board API", lifespan=lifespan)

    # In-memory abuse controls, held on app.state so they persist across requests
    # within this process. Tests may replace these with tiny limits / fake clocks.
    app.state.rate_limiter = SlidingWindowRateLimiter(
        per_minute=settings.rate_limit_per_minute,
        per_hour=settings.rate_limit_per_hour,
    )
    app.state.llm_budget = DailyCallBudget(limit=settings.llm_daily_call_limit)

    # Middleware runs outermost-first in reverse add order. We want: access log
    # (times everything) -> security headers -> gzip -> body-size limit -> app.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    # Compress sizeable responses (room lists, the JS/CSS bundle). Tiny responses
    # are left alone so we don't pay compression cost for no gain.
    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(AccessLogMiddleware)
    register_error_handlers(app)

    @app.get("/api/health")
    def health(db: Session = Depends(get_db)):
        # A real readiness check: confirm the database answers. On failure return
        # 503 in the standard error shape so a load balancer / uptime monitor can
        # tell "process up but not ready" from "all good".
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            logger.exception("Health check failed: database unavailable")
            return JSONResponse(
                status_code=503,
                content={"error": "unavailable", "message": "The service is not ready."},
            )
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
