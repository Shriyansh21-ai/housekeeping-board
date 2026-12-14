"""Single-origin serving: FastAPI serves the built front end and /api together.

The whole product is one service. The API routers (/api/*) and docs (/docs, /redoc,
/openapi.json) are registered first and always win; everything else is the SPA:

  - /assets/*            hashed build output, served by StaticFiles with a long,
                         immutable cache (safe because the file name changes on
                         every build).
  - a GET catch-all      serves a real file from dist when one exists (favicon,
                         vite.svg, ...), otherwise index.html with 200 so client
                         routes like /requests and /guest deep-link and hard-refresh.

Unknown /api/* paths never fall through to index.html: the catch-all re-raises them
as a JSON 404 so the API only ever speaks the {error, message} shape, never HTML.

If the dist directory is missing the app still boots API-only and logs one warning,
so backend tests and `uvicorn` during front-end development keep working.
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.config import settings
from app.errors import NotFoundError

logger = logging.getLogger("app.static")

# Hashed assets can be cached forever; index.html must always be revalidated so a
# new deploy is picked up immediately.
_IMMUTABLE = "public, max-age=31536000, immutable"
_NO_CACHE = "no-cache"

# Paths owned by the API/docs. The catch-all refuses to serve the SPA for these so
# an unknown /api/* path returns JSON, not HTML.
_API_PREFIXES = ("api/", "docs", "redoc", "openapi.json")


def mount_spa(app: FastAPI) -> None:
    """Mount static assets and the SPA fallback onto an already-built app.

    Must be called after the API routers are included so /api/* and the docs
    routes take precedence over the catch-all.
    """
    dist = Path(settings.frontend_dist_dir)
    index = dist / "index.html"

    if not index.is_file():
        logger.warning(
            "Front end not built: %s is missing. Serving API only. "
            "Run `npm run build` in frontend/ to serve the UI from this server.",
            index,
        )
        return

    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.middleware("http")
    async def _asset_cache_headers(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = _IMMUTABLE
        return response

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        # Unknown API/docs paths must stay JSON, never the SPA shell.
        if full_path == "api" or full_path.startswith(_API_PREFIXES):
            raise NotFoundError("Not found.", error="not_found")

        # Serve a real file from dist when one exists (favicon.ico, vite.svg, ...),
        # guarding against path traversal escaping the dist directory.
        if full_path:
            candidate = (dist / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(dist.resolve()):
                return FileResponse(candidate)

        # Everything else is a client route: hand back the SPA shell.
        return FileResponse(index, headers={"Cache-Control": _NO_CACHE})

    logger.info("Serving built front end from %s", dist)
