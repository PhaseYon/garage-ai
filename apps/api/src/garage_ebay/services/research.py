import asyncio
import logging
import textwrap
import uuid
from collections.abc import Awaitable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from garage_ebay.db import in_session
from garage_ebay.models import Condition, Item, PriceRun, ResearchState
from garage_ebay.schemas import Comparable, Findings
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import (
    Label,
    Listing,
    PriceDecision,
    ResearchError,
    SlowSearchError,
    WebListing,
    decide_price,
    fill_fields,
    mark_bad_matches,
    measure_box,
    read_label,
    search_prices,
    write_listing,
)
from garage_ebay.services.items import refresh_draft_status
from garage_ebay.services.market import (
    RatesDownError,
    live_listings,
    older_sales,
    recent_sales,
    web_prices,
)
from garage_ebay.services.photos import read_labels
from garage_ebay.services.pricing import RECENT, enough_sales, to_cents
from garage_ebay.services.queue import claim, mark_failed, put_back
from garage_ebay.services.shipping import Parcel, as_size
from garage_ebay.services.sites import SiteBusyError, SiteUnavailableError
from garage_ebay.services.specifics import CategoryRules, find_rules, fit_specifics
from garage_ebay.tracing import tracer

NO_PRICE = "No price found for this product or a similar one."

SEARCH_FAILURES = ResearchError, SlowSearchError, RatesDownError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Box:
    condition: Condition
    facts: dict[str, str | None]
    category_id: str | None
    is_measured: bool
    findings: Findings | None


async def price_box(item_id: uuid.UUID) -> None:
    if not await in_session(claim, item_id):
        return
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


async def complete_listing(
    facts: dict[str, str | None], category_id: str | None = None
) -> tuple[Listing, str | None]:
    listing = await write_listing(facts)
    category_id = category_id or await find_category(listing)
    if listing.brand and listing.item_type and category_id:
        return listing, category_id
    try:
        searched = await write_listing(facts, search_web=True)
    except SEARCH_FAILURES:
        logger.warning("Writing the listing without the web", exc_info=True)
        return listing, category_id
    filled = {name: value or getattr(listing, name) for name, value in searched}
    return Listing(**filled), category_id or await find_category(searched)


async def find_category(listing: Listing) -> str | None:
    category = await run_in_threadpool(match_category, listing.category_path or "")
    return category.id if category else None


async def complete_fields(listing: Listing, rules: CategoryRules) -> dict[str, str | None]:
    filled = await fill_fields(listing, rules)
    if all(filled.get(name) for name in rules.required):
        return filled
    try:
        return filled | await fill_fields(listing, rules, search_web=True)
    except SEARCH_FAILURES:
        logger.warning("Filling in the fields without the web", exc_info=True)
        return filled


async def find_size(box: Box) -> Parcel | None:
    if box.is_measured:
        return None
    try:
        return await measure_box(box.facts)
    except SEARCH_FAILURES:
        logger.warning("Couldn't find a weight", exc_info=True)
        return None


async def describe(item_id: uuid.UUID, box: Box) -> Findings:
    (listing, category_id), parcel = await asyncio.gather(
        complete_listing(box.facts, box.category_id), find_size(box)
    )
    specifics = await complete_fields(listing, await in_session(find_rules, category_id))
    findings = Findings(product=listing.product, search=listing.search, condition=box.condition)
    await in_session(save_listing, item_id, listing, category_id, specifics, findings)
    if parcel:
        await in_session(save_size, item_id, parcel)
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

    async def decide() -> PriceDecision:
        return await decide_price(item, findings.comparables, findings.live_total)

    async def search() -> list[WebListing]:
        return await search_prices(item, findings.comparables, findings.live_total)

    async def add_web() -> None:
        if findings.has_web:
            return
        has_price = any(c.used for c in findings.comparables)
        try:
            try:
                found = await search()
            except SlowSearchError:
                if enough_sales(good_sales(findings.comparables)):
                    raise
                found = await search()
            add_new(findings, await web_prices(found, only_exact=has_price))
        except SEARCH_FAILURES:
            if not has_price:
                raise
            logger.warning("Pricing without the web", exc_info=True)
        findings.checked = len(findings.comparables)
        findings.has_web = True
        await in_session(save_findings, item_id, findings)

    await gather_evidence(add_recent())
    few_sales = not enough_sales(good_sales(findings.comparables), since=date.today() - RECENT)
    if few_sales:
        await gather_evidence(add_older(), add_live())
    await add_web()
    if not any(c.used for c in findings.comparables):
        raise ResearchError(NO_PRICE)
    decision = await decide()
    if decision.confident or few_sales:
        return decision
    await gather_evidence(add_older(), add_live())
    return await decide()


def add_new(findings: Findings, found: Iterable[Comparable]) -> None:
    seen = {c.url for c in findings.comparables}
    findings.comparables += [c for c in found if c.url not in seen]


def good_sales(comparables: list[Comparable]) -> list[date]:
    return [c.sold_on for c in comparables if c.used and c.sold_on]


def unread_labels(session: Session, item_id: uuid.UUID) -> list[bytes]:
    item = session.get_one(Item, item_id)
    return [] if item.label_read else read_labels(item)


def save_label(session: Session, item_id: uuid.UUID, label: Label) -> None:
    item = lock_unfinished(session, item_id)
    item.product_name = item.product_name or label.product
    if item.condition is Condition.NEW:
        item.condition = label.condition
    item.label_read = True
    session.commit()


def load_box(session: Session, item_id: uuid.UUID) -> Box | None:
    item = lock_unfinished(session, item_id)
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
        category_id=item.category_id,
        is_measured=item.weight_pounds is not None,
        findings=findings if findings and findings.condition == item.condition else None,
    )


def save_listing(
    session: Session,
    item_id: uuid.UUID,
    listing: Listing,
    category_id: str | None,
    specifics: dict[str, str | None],
    findings: Findings,
) -> None:
    item = lock_unfinished(session, item_id)
    item.product_name = item.product_name or listing.product
    item.title = item.title or textwrap.shorten(listing.title, 80, placeholder="") or None
    item.description = item.description or "\n\n".join(listing.paragraphs)
    item.category_id = item.category_id or category_id
    item.brand = item.brand or (listing.brand or "")[:65] or None
    item.item_type = item.item_type or (listing.item_type or "")[:65] or None
    typed = {name: value for name, value in item.specifics.items() if value}
    item.specifics = fit_specifics(find_rules(session, item.category_id), {**specifics, **typed})
    item.research_findings = findings.model_dump(mode="json")
    refresh_draft_status(item)
    session.commit()


def save_size(session: Session, item_id: uuid.UUID, parcel: Parcel) -> None:
    item = lock_unfinished(session, item_id)
    if item.weight_pounds is None:
        for name, value in as_size(parcel).items():
            setattr(item, name, value)
    session.commit()


def save_findings(session: Session, item_id: uuid.UUID, findings: Findings) -> None:
    lock_unfinished(session, item_id).research_findings = findings.model_dump(mode="json")
    session.commit()


def save_price(
    session: Session, item_id: uuid.UUID, findings: Findings, decision: PriceDecision
) -> None:
    item = lock_unfinished(session, item_id)
    price = to_cents(Decimal(str(decision.price)))
    item.price_runs.append(
        PriceRun(
            comparables=[c.model_dump(mode="json") for c in findings.comparables],
            reasoning=decision.reasoning,
            market_price=price,
        )
    )
    item.research_findings = None
    item.market_price = price
    confident = decision.confident and enough_sales(good_sales(findings.comparables))
    item.research_state = ResearchState.READY if confident else ResearchState.LOW_CONFIDENCE
    refresh_draft_status(item)
    session.commit()


def lock_unfinished(session: Session, item_id: uuid.UUID) -> Item:
    item = session.get(Item, item_id, with_for_update=True)
    if item is None:
        raise ResearchError("The box was deleted before the research finished.")
    if not item.is_editable:
        raise ResearchError(f"The box was {item.status} before the research finished.")
    return item
