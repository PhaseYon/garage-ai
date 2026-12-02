"""App settings, read from environment variables or apps/api/.env.

Secrets and per-machine values (database address, later API keys) live outside the
code, so the same code runs on your laptop, in tests and in production.
"""

from functools import lru_cache  # remembers a function's result after the first call

# BaseSettings: like a Pydantic model, but fills fields from environment variables
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Read .env from the current folder; ignore unrelated variables in it
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Filled from DATABASE_URL (names match case-insensitively). Required: startup fails
    # with a clear error if it's missing. Format: postgresql+psycopg://user:pass@host:port/db
    database_url: str


@lru_cache
def get_settings() -> Settings:
    """Load settings once, on first use, so importing the app never needs a .env."""
    return Settings()
