"""Cross-cutting HTTP middleware: body-size limit (STEP 1) and, added in
production hardening, security headers + access logging (STEP 2)."""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject oversized request bodies on the API with 413 before they are read.

    Uses the Content-Length header — cheap and sufficient here (clients set it on
    JSON bodies, and our one write path is small). A body with no Content-Length
    passes this check; Pydantic's 1000-char text bound still caps real content.
    """

    def __init__(self, app, *, max_bytes: int, path_prefix: str = "/api"):
        super().__init__(app)
        self.max_bytes = max_bytes
        self.path_prefix = path_prefix

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith(self.path_prefix):
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    too_large = int(content_length) > self.max_bytes
                except ValueError:
                    too_large = False
                if too_large:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": "payload_too_large",
                            "message": "The request body is too large.",
                        },
                    )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Baseline security headers on every response, plus a Content-Security-Policy
    on HTML (the SPA) only.

    The CSP is NOT applied to /docs or /redoc: Swagger UI and ReDoc load their
    assets from a CDN, and a 'self'-only policy would break them. Those pages are
    developer-facing docs, not the product surface, so they keep the baseline
    headers but no CSP.
    """

    # 'unsafe-inline' is allowed for styles only (Vite injects a small inline
    # style); scripts are NOT allowed inline — the SPA loads a single hashed
    # module from /assets, so there is no inline script to permit.
    CSP = (
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    _NO_CSP_PREFIXES = ("/docs", "/redoc")

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"

        content_type = response.headers.get("content-type", "")
        path = request.url.path
        is_docs = any(path.startswith(p) for p in self._NO_CSP_PREFIXES)
        if content_type.startswith("text/html") and not is_docs:
            response.headers["Content-Security-Policy"] = self.CSP
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    """One concise line per request: method, path (no query string), status,
    duration. Health checks log at DEBUG so they don't drown the log when an
    uptime monitor polls every few minutes. Never logs bodies, headers, query
    strings, guest text, or secrets."""

    def __init__(self, app, *, health_path: str = "/api/health"):
        super().__init__(app)
        self.health_path = health_path
        self._logger = logging.getLogger("app.access")

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        path = request.url.path  # deliberately excludes the query string
        level = logging.DEBUG if path == self.health_path else logging.INFO
        self._logger.log(
            level, "%s %s %d %.1fms", request.method, path, response.status_code, duration_ms
        )
        return response
