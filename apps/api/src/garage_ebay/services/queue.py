import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from garage_ebay.db import in_session
from garage_ebay.models import Item, ResearchState

BOXES_AT_ONCE = 8
IDLE_SECONDS = 1
MAX_TRIES = 3
TOO_BUSY = "Claude or a lookup site stayed too busy. Try again later."

logger = logging.getLogger(__name__)


async def run_queue(work: Callable[[uuid.UUID], Awaitable[None]]) -> None:
    slots = asyncio.Semaphore(BOXES_AT_ONCE)

    async def work_on(item_id: uuid.UUID) -> None:
        try:
            await work(item_id)
        except Exception:
            logger.exception("Couldn't save the research for item %s", item_id)
        finally:
            slots.release()

    async with asyncio.TaskGroup() as boxes:
        while True:
            await slots.acquire()
            while (item_id := await _next_or_none()) is None:
                await asyncio.sleep(IDLE_SECONDS)
            boxes.create_task(work_on(item_id))


def claim_next(session: Session) -> uuid.UUID | None:
    item = session.scalar(
        select(Item)
        .where(Item.research_state == ResearchState.WAITING, Item.research_at <= func.now())
        .order_by(Item.research_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if item is None:
        return None
    item.research_state = ResearchState.RUNNING
    item.research_tries += 1
    item_id = item.id
    session.commit()
    return item_id


async def put_back(item_id: uuid.UUID, until: datetime) -> None:
    def save(session: Session) -> None:
        item = session.get_one(Item, item_id, with_for_update=True)
        if item.research_tries >= MAX_TRIES:
            item.research_state = ResearchState.FAILED
            item.research_error = TOO_BUSY
        else:
            item.research_state = ResearchState.WAITING
            item.research_at = until
        session.commit()

    await in_session(save)


async def mark_failed(item_id: uuid.UUID, message: str) -> None:
    def save(session: Session) -> None:
        item = session.get_one(Item, item_id, with_for_update=True)
        item.research_state = ResearchState.FAILED
        item.research_error = message
        session.commit()

    await in_session(save)


async def requeue_interrupted() -> None:
    def save(session: Session) -> None:
        interrupted = update(Item).where(Item.research_state == ResearchState.RUNNING)
        session.execute(interrupted.values(research_state=ResearchState.WAITING))
        session.commit()

    await in_session(save)


async def _next_or_none() -> uuid.UUID | None:
    try:
        return await in_session(claim_next)
    except Exception:
        logger.exception("Couldn't read the queue")
        return None
