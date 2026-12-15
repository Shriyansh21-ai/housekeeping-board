"""One consistent error shape for the whole API.

Every error response is {"error": "<machine_code>", "message": "<human sentence>"}:
  - NotFoundError    -> 404 (unknown resource)
  - ConflictError    -> 409 (invalid state transition)
  - ValidationFailed -> 422 (bad input)

FastAPI's own request-validation errors are remapped to the same shape so clients
never see two different error formats.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base for errors we raise deliberately. Carries a machine code + message,
    and optional response headers (e.g. Retry-After on a 429)."""

    status_code: int = 400
    error: str = "error"

    def __init__(
        self,
        message: str,
        *,
        error: str | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.message = message
        if error is not None:
            self.error = error
        self.headers = headers or {}


class NotFoundError(AppError):
    status_code = 404
    error = "not_found"


class ConflictError(AppError):
    status_code = 409
    error = "conflict"


class ValidationFailed(AppError):
    status_code = 422
    error = "validation_failed"


class RateLimited(AppError):
    """429 for a client over the per-IP request rate. The request is not saved."""

    status_code = 429
    error = "rate_limited"

    def __init__(self, retry_after: int):
        super().__init__(
            "You're sending requests too quickly. Please wait a minute and try again.",
            error="rate_limited",
            headers={"Retry-After": str(retry_after)},
        )


def _body(error: str, message: str) -> dict[str, str]:
    return {"error": error, "message": message}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(exc.error, exc.message),
            headers=exc.headers or None,
        )

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Surface the first problem in a human sentence; keep the shape stable.
        first = exc.errors()[0] if exc.errors() else None
        if first:
            loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
            message = f"{loc}: {first.get('msg')}" if loc else first.get("msg", "Invalid request.")
        else:
            message = "Invalid request."
        return JSONResponse(status_code=422, content=_body("validation_failed", message))

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Covers 404 unknown route, 405, etc. Map the status to a machine code.
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(status_code=exc.status_code, content=_body(code, message))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Last resort: log the real cause server-side, tell the client nothing
        # about internals. Keeps the single error shape even for 500s.
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_body("internal_error", "Something went wrong on our side."),
        )
