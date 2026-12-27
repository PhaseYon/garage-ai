import asyncio
import logging
import textwrap
import uuid
from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func
from sqlalchemy.orm import Session

from garage_ebay.db import in_session
from garage_ebay.models import Condition, Item, PriceRun, ResearchState
from garage_ebay.schemas import Category, Comparable
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import (
    Listing,
    ResearchError,
    decide_price,
    mark_bad_matches,
    write_listing,
)
from garage_ebay.services.items import (
    EDITABLE_STATUSES,
    ItemRuleError,
    get_preferences,
    lock_editable,
    refresh_draft_status,
)
from garage_ebay.services.market import (
    live_listings,
    lookup_product,
    older_sales,
    recent_sales,
    to_comparables,
)
from garage_ebay.services.photos import photo_path
from garage_ebay.services.pricing import RECENT, enough_sales, to_cents
from garage_ebay.services.queue import mark_failed, put_back
from garage_ebay.services.sites import SiteBusyError, SiteUnavailableError

MAX_RUNS = 4
MAX_PHOTOS = 3

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Box:
    photo_ids: list[uuid.UUID]
    condition: Condition
    facts: dict[str, str | None]


@dataclass(frozen=True)
class Price:
    amount: Decimal | None
    reasoning: str
    comparables: list[Comparable]


def begin_research(
    session: Session, item: Item, hint: str | None = None, product_name: str | None = None
) -> None:
    lock_editable(session, item)
    if item.research_state is ResearchState.RUNNING:
        raise ItemRuleError("This item is already being researched.")
    if not item.photos:
        raise ItemRuleError("Add a photo before starting the research.")
    if len(item.price_runs) >= MAX_RUNS:
        raise ItemRuleError("This item has used all its research retries.")
    if product_name:
        item.product_name = product_name
        item.barcode_checked = True
    item.research_hint = hint
    item.research_error = None
    item.research_tries = 0
    item.research_at = func.now()
    item.research_state = ResearchState.WAITING
    session.commit()


async def run_research(item_id: uuid.UUID) -> None:
    try:
        await _identify_and_price(item_id)
    except SiteBusyError as busy:
        await put_back(item_id, busy.until)
    except ResearchError as error:
        await mark_failed(item_id, str(error))
    except Exception:
        logger.exception("Research failed for item %s", item_id)
        await mark_failed(item_id, "Something went wrong during the research. Try again.")


async def _identify_and_price(item_id: uuid.UUID) -> None:
    if upc := await in_session(unchecked_barcode, item_id):
        await in_session(save_product_name, item_id, await lookup_product(upc))
    box = await in_session(load_box, item_id)
    if box is None:
        return
    photos = [await run_in_threadpool(photo_path(id).read_bytes) for id in box.photo_ids]
    listing = await write_listing(photos, box.facts)
    if not listing.product or not listing.search:
        await in_session(ask_for_name, item_id)
        return
    category = await run_in_threadpool(match_category, listing.category_path or "")
    await in_session(save_listing, item_id, listing, category)
    price = await find_price(listing.product, listing.search, box)
    await in_session(save_price, item_id, price)


async def find_price(product: str, search: str, box: Box) -> Price:
    item = {**box.facts, "product": product}
    comparables = await _or_nothing(recent_sales(search, box.condition)) or []
    await mark_bad_matches(item, comparables)
    live_total = None
    if not enough_sales(_good_sales(comparables), since=date.today() - RECENT):
        older, live = await asyncio.gather(
            _or_nothing(older_sales(search, box.condition)),
            _or_nothing(live_listings(search, box.condition)),
        )
        listings, live_total = live or ([], None)
        seen = {c.url for c in comparables}
        more = [c for c in [*(older or []), *listings] if c.url not in seen]
        await mark_bad_matches(item, more)
        comparables += more
    decision = await decide_price(item, comparables, live_total)
    return Price(
        amount=to_cents(Decimal(str(decision.price))) if decision.price else None,
        reasoning=decision.reasoning,
        comparables=comparables + to_comparables(w.model_dump() for w in decision.web_listings),
    )


async def _or_nothing[Found](lookup: Awaitable[Found]) -> Found | None:
    try:
        return await lookup
    except SiteUnavailableError:
        return None


def _good_sales(comparables: list[Comparable]) -> list[date]:
    return [c.sold_on for c in comparables if c.used and c.sold_on]


def unchecked_barcode(session: Session, item_id: uuid.UUID) -> str | None:
    item = session.get_one(Item, item_id)
    return None if item.barcode_checked else item.upc


def save_product_name(session: Session, item_id: uuid.UUID, name: str | None) -> None:
    item = session.get_one(Item, item_id, with_for_update=True)
    item.product_name = item.product_name or name
    item.barcode_checked = True
    session.commit()


def load_box(session: Session, item_id: uuid.UUID) -> Box | None:
    item = session.get_one(Item, item_id, with_for_update=True)
    if not item.photos:
        item.research_state = ResearchState.PENDING
        session.commit()
        return None
    return Box(
        photo_ids=[photo.id for photo in item.photos[-MAX_PHOTOS:]],
        condition=item.condition,
        facts={
            "product_name": item.product_name or item.title,
            "condition": item.condition.value,
            "owner_hint": item.research_hint,
        },
    )


def ask_for_name(session: Session, item_id: uuid.UUID) -> None:
    lock_unfinished(session, item_id).research_state = ResearchState.NEEDS_NAME
    session.commit()


def save_listing(
    session: Session, item_id: uuid.UUID, listing: Listing, category: Category | None
) -> None:
    item = lock_unfinished(session, item_id)
    item.product_name = item.product_name or listing.product
    item.title = item.title or textwrap.shorten(listing.title, 80, placeholder="") or None
    item.description = item.description or "\n\n".join(listing.paragraphs)
    item.category_id = item.category_id or (category.id if category else None)
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def save_price(session: Session, item_id: uuid.UUID, price: Price) -> None:
    item = lock_unfinished(session, item_id)
    item.price_runs.append(
        PriceRun(
            hint=item.research_hint,
            comparables=[c.model_dump(mode="json") for c in price.comparables],
            reasoning=price.reasoning,
            market_price=price.amount,
        )
    )
    item.market_price = price.amount or item.market_price
    confident = price.amount and enough_sales(_good_sales(price.comparables))
    item.research_state = ResearchState.READY if confident else ResearchState.LOW_CONFIDENCE
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def lock_unfinished(session: Session, item_id: uuid.UUID) -> Item:
    item = session.get_one(Item, item_id, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ResearchError(f"The item was {item.status} before the research finished.")
    return item
