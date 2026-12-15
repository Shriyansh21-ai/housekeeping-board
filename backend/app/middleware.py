"""Cross-cutting HTTP middleware: body-size limit (STEP 1) and, added in
production hardening, security headers + access logging (STEP 2)."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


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
