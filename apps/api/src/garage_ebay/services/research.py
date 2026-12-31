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
from garage_ebay.schemas import Comparable, Findings
from garage_ebay.services.categories import Category, match_category
from garage_ebay.services.claude import (
    Label,
    Listing,
    PriceDecision,
    ResearchError,
    decide_price,
    mark_bad_matches,
    read_label,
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
    older_sales,
    recent_sales,
    to_comparables,
)
from garage_ebay.services.photos import label_paths
from garage_ebay.services.pricing import RECENT, enough_sales, to_cents
from garage_ebay.services.queue import failures_in_a_row, mark_failed, put_back
from garage_ebay.services.sites import SiteBusyError, SiteUnavailableError
from garage_ebay.tracing import tracer

NO_PRICE = "No price found for this product or a similar one."

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Box:
    condition: Condition
    facts: dict[str, str | None]
    findings: Findings | None


def name_product(session: Session, item: Item, product_name: str) -> None:
    lock_editable(session, item)
    if item.research_state is ResearchState.RUNNING:
        raise ItemRuleError("This item is already being researched.")
    if item.price_runs:
        raise ItemRuleError("This item already has a price. Edit it instead.")
    item.product_name = product_name
    item.label_read = True
    item.research_findings = None
    item.research_error = None
    item.research_tries = 0
    item.research_at = func.now()
    item.research_state = ResearchState.WAITING
    refresh_draft_status(item, get_preferences(session))
    session.commit()


async def run_research(item_id: uuid.UUID) -> None:
    try:
        with tracer.start_as_current_span("research", attributes={"item_id": str(item_id)}):
            await research_box(item_id)
    except SiteBusyError as busy:
        await in_session(put_back, item_id, busy.until)
    except ResearchError as error:
        await in_session(mark_failed, item_id, str(error))
    except Exception:
        logger.exception("Research failed for item %s", item_id)
        message = "Something went wrong during the research."
        await in_session(mark_failed, item_id, message)


async def research_box(item_id: uuid.UUID) -> None:
    if photos := await in_session(unread_labels, item_id):
        await in_session(save_label, item_id, await read_label(photos))
    box = await in_session(load_box, item_id)
    if box is None:
        return
    findings = box.findings or await describe(item_id, box)
    decision = await find_price(item_id, findings, box)
    await in_session(save_price, item_id, findings, decision)


async def describe(item_id: uuid.UUID, box: Box) -> Findings:
    listing = await write_listing(box.facts)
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

    async def decide(*, search_web: bool = False) -> PriceDecision:
        return await decide_price(
            item, findings.comparables, findings.live_total, search_web=search_web
        )

    await gather_evidence(add_recent())
    if enough_sales(good_sales(findings.comparables), since=date.today() - RECENT):
        decision = await decide()
        if decision.confident:
            return decision
    await gather_evidence(add_older(), add_live())
    if enough_sales(good_sales(findings.comparables)):
        decision = await decide()
        if decision.confident:
            return decision
    decision = await decide(search_web=True)
    findings.comparables += to_comparables(w.model_dump() for w in decision.web_listings)
    return decision


def add_new(findings: Findings, found: Iterable[Comparable]) -> None:
    seen = {c.url for c in findings.comparables}
    findings.comparables += [c for c in found if c.url not in seen]


def good_sales(comparables: list[Comparable]) -> list[date]:
    return [c.sold_on for c in comparables if c.used and c.sold_on]


def unread_labels(session: Session, item_id: uuid.UUID) -> list[bytes]:
    if session.get_one(Item, item_id).label_read:
        return []
    return [path.read_bytes() for path in label_paths(item_id)]


def save_label(session: Session, item_id: uuid.UUID, label: Label) -> None:
    item = lock_unfinished(session, item_id)
    item.product_name = item.product_name or label.product
    if item.condition is Condition.NEW:
        item.condition = label.condition
    item.label_read = True
    session.commit()


def load_box(session: Session, item_id: uuid.UUID) -> Box | None:
    item = session.get_one(Item, item_id, with_for_update=True)
    product_name = item.product_name or item.title
    if not product_name:
        item.research_state = ResearchState.NEEDS_NAME
        session.commit()
        return None
    findings = item.research_findings and Findings.model_validate(item.research_findings)
    return Box(
        condition=item.condition,
        facts={
            "product_name": product_name,
            "condition": item.condition.value,
        },
        findings=findings if findings and findings.condition == item.condition else None,
    )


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
    item.brand = item.brand or (listing.brand or "")[:65] or None
    item.item_type = item.item_type or (listing.item_type or "")[:65] or None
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
            comparables=[c.model_dump(mode="json") for c in findings.comparables],
            reasoning=decision.reasoning,
            market_price=price,
        )
    )
    item.research_findings = None
    item.market_price = price or item.market_price
    confident = price and decision.confident and enough_sales(good_sales(findings.comparables))
    item.research_state = ResearchState.READY if confident else ResearchState.LOW_CONFIDENCE
    if not price:
        item.research_state = ResearchState.FAILED
        item.research_error = NO_PRICE
    failures_in_a_row.clear()
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def lock_unfinished(session: Session, item_id: uuid.UUID) -> Item:
    item = session.get_one(Item, item_id, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ResearchError(f"The item was {item.status} before the research finished.")
    return item
