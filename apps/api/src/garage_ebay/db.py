"""Database connection and the per-request session.

The engine is the long-lived connection pool (one per app); a session is one short unit
of work (one per request). Requests borrow a pooled connection instead of opening a new
one each time, which is slow.
"""

from collections.abc import Iterator  # type for a function that yields
from functools import lru_cache  # build the engine once and reuse it

from sqlalchemy import Engine, create_engine  # connection pool type and its constructor
from sqlalchemy.orm import Session  # unit of work: tracks changes, commits or rolls back

from garage_ebay.config import get_settings


# Created on first use, not at import, so tests and tools can import this module
# without a database or a .env.
@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping checks a pooled connection still works before handing it out
    # (e.g. after the database restarted), instead of failing the request
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed when the request ends."""
    # `yield` hands the session to the endpoint and pauses; when the request finishes,
    # the `with` block closes it, rolling back anything not committed.
    with Session(get_engine()) as session:
        yield session
