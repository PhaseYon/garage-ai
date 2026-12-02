"""App settings, read from environment variables or apps/api/.env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # e.g. postgresql+psycopg://garage:garage@localhost:5432/garage_ebay
    database_url: str


@lru_cache
def get_settings() -> Settings:
    """Load settings once, on first use, so importing the app never needs a .env."""
    return Settings()
