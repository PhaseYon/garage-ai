import asyncio
import logging
import textwrap
import uuid
from collections.abc import Awaitable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func
from sqlalchemy.orm import Session

from garage_ebay.db import in_session
from garage_ebay.models import Condition, Item, PriceRun, ResearchState
from garage_ebay.schemas import Category, Comparable, Findings
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import (
    Listing,
    PriceDecision,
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
NO_PRICE = "No price found for this product or a similar one."

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Box:
    photo_ids: list[uuid.UUID]
    condition: Condition
    facts: dict[str, str | None]
    findings: Findings | None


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
    if product_name or hint != item.research_hint:
        item.research_findings = None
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
        await identify_and_price(item_id)
    except SiteBusyError as busy:
        await in_session(put_back, item_id, busy.until)
    except ResearchError as error:
        await in_session(mark_failed, item_id, str(error))
    except Exception:
        logger.exception("Research failed for item %s", item_id)
        message = "Something went wrong during the research. Try again."
        await in_session(mark_failed, item_id, message)


async def identify_and_price(item_id: uuid.UUID) -> None:
    if upc := await in_session(unchecked_barcode, item_id):
        await in_session(save_product_name, item_id, await lookup_product(upc))
    box = await in_session(load_box, item_id)
    if box is None:
        return
    findings = box.findings or await identify(item_id, box)
    if findings:
        decision = await find_price(item_id, findings, box)
        await in_session(save_price, item_id, findings, decision)


async def identify(item_id: uuid.UUID, box: Box) -> Findings | None:
    photos = [await run_in_threadpool(photo_path(id).read_bytes) for id in box.photo_ids]
    listing = await write_listing(photos, box.facts)
    if not listing.product or not listing.search:
        await in_session(ask_for_name, item_id)
        return None
    category = await run_in_threadpool(match_category, listing.category_path or "")
    findings = Findings(product=listing.product, search=listing.search, condition=box.condition)
    await in_session(save_listing, item_id, listing, category, findings)
    return findings


async def find_price(item_id: uuid.UUID, findings: Findings, box: Box) -> PriceDecision:
    item = {**box.facts, "product": findings.product}
    query = findings.search, findings.condition

    async def add_recent() -> None:
        if not findings.has_recent:
            add_new(findings, await recent_sales(*query))
            findings.has_recent = True

    async def add_older() -> None:
        if not findings.has_older:
            add_new(findings, await older_sales(*query))
            findings.has_older = True

    async def add_live() -> None:
        if findings.live_total is None:
            listings, findings.live_total = await live_listings(*query)
            add_new(findings, listings)

    async def gather_evidence(*lookups: Awaitable[None]) -> None:
        outcomes = await asyncio.gather(*lookups, return_exceptions=True)
        await in_session(save_findings, item_id, findings)
        for error in outcomes:
            if error and not isinstance(error, SiteUnavailableError):
                raise error
        await mark_bad_matches(item, findings.comparables[findings.checked :])
        findings.checked = len(findings.comparables)
        await in_session(save_findings, item_id, findings)

    await gather_evidence(add_recent())
    if not enough_sales(good_sales(findings.comparables), since=date.today() - RECENT):
        await gather_evidence(add_older(), add_live())
    decision = await decide_price(item, findings.comparables, findings.live_total)
    findings.comparables += to_comparables(w.model_dump() for w in decision.web_listings)
    return decision


def add_new(findings: Findings, found: Iterable[Comparable]) -> None:
    seen = {c.url for c in findings.comparables}
    findings.comparables += [c for c in found if c.url not in seen]


def good_sales(comparables: list[Comparable]) -> list[date]:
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
    findings = item.research_findings and Findings.model_validate(item.research_findings)
    return Box(
        photo_ids=[photo.id for photo in item.photos[-MAX_PHOTOS:]],
        condition=item.condition,
        facts={
            "product_name": item.product_name or item.title,
            "condition": item.condition.value,
            "owner_hint": item.research_hint,
        },
        findings=findings if findings and findings.condition == item.condition else None,
    )


def ask_for_name(session: Session, item_id: uuid.UUID) -> None:
    lock_unfinished(session, item_id).research_state = ResearchState.NEEDS_NAME
    session.commit()


def save_listing(
    session: Session,
    item_id: uuid.UUID,
    listing: Listing,
    category: Category | None,
    findings: Findings,
) -> None:
    item = lock_unfinished(session, item_id)
    item.product_name = item.product_name or listing.product
    item.title = item.title or textwrap.shorten(listing.title, 80, placeholder="") or None
    item.description = item.description or "\n\n".join(listing.paragraphs)
    item.category_id = item.category_id or (category.id if category else None)
    item.research_findings = findings.model_dump(mode="json")
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def save_findings(session: Session, item_id: uuid.UUID, findings: Findings) -> None:
    lock_unfinished(session, item_id).research_findings = findings.model_dump(mode="json")
    session.commit()


def save_price(
    session: Session, item_id: uuid.UUID, findings: Findings, decision: PriceDecision
) -> None:
    item = lock_unfinished(session, item_id)
    price = to_cents(Decimal(str(decision.price))) if decision.price else None
    item.price_runs.append(
        PriceRun(
            hint=item.research_hint,
            comparables=[c.model_dump(mode="json") for c in findings.comparables],
            reasoning=decision.reasoning,
            market_price=price,
        )
    )
    item.research_findings = None
    item.market_price = price or item.market_price
    confident = price and enough_sales(good_sales(findings.comparables))
    item.research_state = ResearchState.READY if confident else ResearchState.LOW_CONFIDENCE
    if not price:
        item.research_state = ResearchState.FAILED
        item.research_error = NO_PRICE
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def lock_unfinished(session: Session, item_id: uuid.UUID) -> Item:
    item = session.get_one(Item, item_id, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ResearchError(f"The item was {item.status} before the research finished.")
    return item
