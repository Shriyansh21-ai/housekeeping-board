"""Application settings, loaded from environment variables (or a .env file).

The app must boot with no LLM settings configured, so every LLM field is optional.
The LLM API key lives only here on the server and is never sent to the front end.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./housekeeping.db"

    # Optional LLM configuration. Absent values are fine; the AI feature falls
    # back to staff review when the provider/key are missing.
    llm_provider: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_timeout_seconds: float = 10.0


settings = Settings()
