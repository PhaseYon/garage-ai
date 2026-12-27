import logging
import re
import textwrap
import uuid
from functools import lru_cache

import httpx
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import ColumnElement, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from garage_ebay.db import get_async_engine
from garage_ebay.models import Item, PriceRun, ResearchState
from garage_ebay.schemas import Category
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import Draft, ResearchError, draft_listing
from garage_ebay.services.items import (
    EDITABLE_STATUSES,
    ItemRuleError,
    get_preferences,
    lock_editable,
    refresh_draft_status,
)
from garage_ebay.services.photos import photo_path
from garage_ebay.services.pricing import MIN_GOOD_COMPARABLES, market_price

MAX_RUNS = 4
MAX_PHOTOS = 3
UPC_LOOKUP_URL = "https://api.upcitemdb.com/prod/trial/lookup"

logger = logging.getLogger(__name__)


def begin_research(session: Session, item: Item) -> None:
    lock_editable(session, item)
    if item.research_state is ResearchState.RUNNING:
        raise ItemRuleError("This item is already being researched.")
    if not item.photos:
        raise ItemRuleError("Add a photo before starting the research.")
    if len(item.price_runs) >= MAX_RUNS:
        raise ItemRuleError("This item has used all its research retries.")
    item.research_state = ResearchState.RUNNING
    item.research_error = None
    session.commit()


async def run_research(item_id: uuid.UUID, hint: str | None = None) -> None:
    try:
        async with AsyncSession(get_async_engine()) as session:
            photo_ids, facts = await session.run_sync(load_item, item_id, hint)
        photos = [await run_in_threadpool(photo_path(id).read_bytes) for id in photo_ids]
        catalog_match = await lookup_product(facts["barcode"])
        draft = await draft_listing(photos, {**facts, "catalog_match": catalog_match})
        category = await run_in_threadpool(match_category, draft.category_path or "")
        async with AsyncSession(get_async_engine()) as session:
            await session.run_sync(save_draft, item_id, hint, draft, category)
    except ResearchError as error:
        await _mark_failed(str(error), Item.id == item_id)
    except Exception:
        logger.exception("Research failed for item %s", item_id)
        message = "Something went wrong during the research. Try again."
        await _mark_failed(message, Item.id == item_id)


async def fail_interrupted_research() -> None:
    await _mark_failed("The app was closed during the research. Try again.")


def load_item(
    session: Session, item_id: uuid.UUID, hint: str | None
) -> tuple[list[uuid.UUID], dict[str, str | None]]:
    item = session.get_one(Item, item_id)
    facts = {"barcode": item.upc, "condition": item.condition.value, "owner_hint": hint}
    return [photo.id for photo in item.photos[-MAX_PHOTOS:]], facts


@lru_cache
def get_lookup_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=5)


async def lookup_product(upc: str | None) -> str | None:
    try:
        response = await get_lookup_client().get(UPC_LOOKUP_URL, params={"upc": upc})
        response.raise_for_status()
        return str(response.json()["items"][0]["title"])
    except httpx.HTTPError, ValueError, LookupError, TypeError:
        return None


def save_draft(
    session: Session, item_id: uuid.UUID, hint: str | None, draft: Draft, category: Category | None
) -> None:
    item = session.get_one(Item, item_id, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ResearchError(f"The item was {item.status} before the research finished.")

    comparables = [
        c for c in draft.comparables if c.total_price > 0 and re.match(r"https?://", c.url)
    ]
    good = [c.total_price for c in comparables if c.used]
    price = market_price(good)
    item.price_runs.append(
        PriceRun(
            hint=hint,
            comparables=[c.model_dump(mode="json") for c in comparables],
            market_price=price,
        )
    )
    item.title = item.title or textwrap.shorten(draft.title, 80, placeholder="") or None
    item.description = item.description or "\n\n".join(draft.paragraphs)
    item.category_id = item.category_id or (category.id if category else None)
    item.market_price = price or item.market_price
    enough = len(good) >= MIN_GOOD_COMPARABLES
    item.research_state = ResearchState.READY if enough else ResearchState.LOW_CONFIDENCE
    refresh_draft_status(item, get_preferences(session))
    session.commit()


async def _mark_failed(message: str, *where: ColumnElement[bool]) -> None:
    async with AsyncSession(get_async_engine()) as session:
        await session.execute(
            update(Item)
            .where(Item.research_state == ResearchState.RUNNING, *where)
            .values(research_state=ResearchState.FAILED, research_error=message)
        )
        await session.commit()
