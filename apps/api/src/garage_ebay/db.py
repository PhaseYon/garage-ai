from collections.abc import Callable, Iterator
from functools import lru_cache
from typing import Concatenate

from sqlalchemy import Engine, NullPool, create_engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings

REPLACE_AFTER_SECONDS = 240


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url, pool_pre_ping=True, pool_recycle=REPLACE_AFTER_SECONDS
    )


@lru_cache
def get_async_engine() -> AsyncEngine:
    return create_async_engine(get_settings().database_url, poolclass=NullPool)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session


async def in_session[**P, T](
    work: Callable[Concatenate[Session, P], T], *args: P.args, **kwargs: P.kwargs
) -> T:
    async with AsyncSession(get_async_engine()) as session:
        return await session.run_sync(work, *args, **kwargs)
