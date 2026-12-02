"""Database connection and the per-request session."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping checks a pooled connection still works before handing it out
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed when the request ends."""
    with Session(get_engine()) as session:
        yield session
