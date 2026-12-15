"""Application settings, loaded from environment variables (or a .env file).

The app must boot with no LLM settings configured, so every LLM field is optional.
The LLM API key lives only here on the server and is never sent to the front end.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the built front end relative to THIS file, not the working directory, so
# the single-origin server finds frontend/dist whether it is launched from backend/
# or the repo root. config.py lives at <repo>/backend/app/config.py.
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_DIST = _REPO_ROOT / "frontend" / "dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./housekeeping.db"

    # Directory of the built front end (Vite dist/). Served at the same origin as
    # /api. If it is missing the app still boots API-only (see app.static).
    frontend_dist_dir: str = str(_DEFAULT_DIST)

    # Optional LLM configuration. Absent values are fine; the AI feature falls
    # back to staff review when the provider/key are missing.
    llm_provider: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_timeout_seconds: float = 10.0

    # Abuse controls for POST /api/guest-requests (the only endpoint that spends
    # money). The rate limiter is in-memory and per client IP; the daily budget is
    # an in-memory counter keyed by UTC date. Both reset on restart and are
    # per-process (single worker) — see NOTES.md.
    rate_limit_per_minute: int = 6
    rate_limit_per_hour: int = 40
    llm_daily_call_limit: int = 300

    # Reject request bodies larger than this on /api (Content-Length check -> 413).
    max_request_bytes: int = 32768


settings = Settings()
