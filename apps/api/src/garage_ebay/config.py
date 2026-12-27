from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str
    photo_dir: Path = Path("data/photos")
    anthropic_api_key: str | None = None
    soldcomps_api_key: str | None = None
    compsapi_api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
