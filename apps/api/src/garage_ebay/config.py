from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str
    photo_dir: Path = Path("data/photos")
    anthropic_api_key: str | None = None
    soldcomps_api_key: str | None = None
    compsapi_api_key: str | None = None
    auth: Literal["clerk", "local"] = "clerk"
    clerk_issuer: str | None = None
    clerk_secret_key: str | None = None
    owner_email: str | None = None
    s3_bucket: str | None = None
    queue_url: str | None = None
    aws_region: str = "us-east-2"
    web_url: str = "http://localhost:3000"
    sentry_dsn: str | None = None
    otel_exporter_otlp_endpoint: str | None = None
    otel_exporter_otlp_headers: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
