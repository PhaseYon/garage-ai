"""Database connection and the per-request session.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Connection. An open line between the app and Postgres. Opening one is slow (network
handshake plus login), so the app doesn't open one per request.

Connection pool (the "engine"). A few connections kept open and lent out: a request
borrows one, uses it, and gives it back. There's one engine for the whole app.

Session. One unit of work on a borrowed connection: it tracks the rows you load and
change, and saves them together on commit(). Each request gets its own session, so two
requests never mix their changes.

A request's lifecycle: FastAPI calls get_session() -> the endpoint runs with the session
-> the request ends -> the session closes (uncommitted changes are rolled back) -> the
connection goes back to the pool.
"""

from collections.abc import Iterator
# What: the type hint for a function that `yield`s values.
# Used for: get_session's return type.
# Why: mypy needs it; get_session yields a session instead of returning one.

from functools import lru_cache
# What: a decorator that remembers a function's result after the first call.
# Used for: get_engine() builds the connection pool once and reuses it.
# Why: a new pool per request would open new connections every time.

from sqlalchemy import Engine, create_engine
# What: SQLAlchemy's connection pool (Engine) and the function that creates one.
# Used for: get_engine() below.
# Why: the pool keeps a few connections open and lends them out.

from sqlalchemy.orm import Session
# What: a session: one unit of database work.
# Used for: each request gets one, from get_session().
# Why: it tracks changes and saves them together on commit(), or none of them.

from garage_ebay.config import get_settings
# What: the app's settings.
# Used for: the database URL.
# Why: the URL comes from .env, not from the code.


@lru_cache
def get_engine() -> Engine:
    # What: the app's single connection pool.
    # Used for: every session borrows connections from it.
    # Why: created on first use, not at import, so tests and tools can import this module
    #   without a database or a .env.
    return create_engine(get_settings().database_url, pool_pre_ping=True)
    # pool_pre_ping: test a pooled connection before lending it out, so a database
    # restart doesn't make the next request fail on a dead connection


def get_session() -> Iterator[Session]:
    # What: provides one session per request (a FastAPI dependency).
    # Used for: endpoints receive it through SessionDep in routes/items.py.
    # Why: the session always closes when the request ends, even after an error,
    #   rolling back anything not committed.
    # Syntax: `with ... as session:` closes the session when the block ends. `yield` hands
    #   it to the endpoint and pauses here until the request finishes.
    """FastAPI dependency: one session per request, closed when the request ends."""
    with Session(get_engine()) as session:
        yield session
