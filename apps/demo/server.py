import asyncio
import io
import json
import shutil
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import date, timedelta
from decimal import Decimal
from math import dist
from pathlib import Path
from statistics import median
from typing import Any
from unittest.mock import patch

import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from fake_boxes import PRODUCTS, YOU, fill
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageColor
from sqlalchemy import make_url, select, text
from sqlalchemy.orm import Session
from starlette.middleware.base import RequestResponseEndpoint

from garage_ebay.config import get_settings
from garage_ebay.db import get_engine
from garage_ebay.main import app as api
from garage_ebay.models import Condition, Garage, Member
from garage_ebay.routes import garages, members
from garage_ebay.routes.access import signed_in_email
from garage_ebay.schemas import Comparable, Findings
from garage_ebay.services import exports, research
from garage_ebay.services.categories import load_categories
from garage_ebay.services.claude import (
    Label,
    Listing,
    PriceDecision,
    ResearchError,
    WebListing,
)
from garage_ebay.services.research import Box, describe
from garage_ebay.services.shipping import Parcel
from garage_ebay.services.specifics import CategoryRules
from garage_ebay.worker import run_worker

STATIC = Path(__file__).parent / "static"
BOXES: dict[str, dict[str, Any]] = {
    box["id"]: box for box in json.loads((STATIC / "boxes.json").read_text())
}
GARAGE_BOXES = [
    {
        "title": title,
        "type": kind,
        "category": load_categories()[category].path,
        "prices": [round(price * change) for change in (0.9, 1.02, 1.08)],
    }
    for title, kind, category, price in PRODUCTS
]
UNREADABLE = {"unknown": True}
STEP_SECONDS = 1.5
UNKNOWN = "Unknown box"
SCRIPTS = (
    b'<head><script src="/demo/pretend-camera.js"></script>'
    b'<script type="module" src="/demo/activity.js"></script>'
)
PAGE_HEADERS = ("content-type", "cache-control", "location", "vary")

Entry = dict[str, str | None]
latest: dict[str, Any] = {"name": None, "steps": []}
box_log: ContextVar[list[Entry]] = ContextVar("box_log")

settings = get_settings()
settings.database_url = (
    make_url(settings.database_url)
    .set(database="garage_ebay_demo")
    .render_as_string(hide_password=False)
)
settings.photo_dir = Path(__file__).parent / "data/photos"
settings.anthropic_api_key = settings.soldcomps_api_key = settings.compsapi_api_key = None
settings.sentry_dsn = settings.otel_exporter_otlp_endpoint = None
settings.auth = "clerk"
settings.owner_email = YOU
settings.s3_bucket = settings.queue_url = settings.clerk_secret_key = None


def sample_box(title: str) -> dict[str, Any]:
    samples = [*BOXES.values(), *GARAGE_BOXES]
    return next((box for box in samples if box["title"] == title), {"prices": [35]})


def sample_sale(title: str, price: int, days_ago: int) -> Comparable:
    return Comparable(
        title=title,
        url="https://example.com/sample",
        source="Sample sales",
        total_price=Decimal(price),
        sold_on=date.today() - timedelta(days=days_ago),
    )


def start_log(name: str | None, kept: Sequence[Entry] = ()) -> None:
    steps = list(kept)
    box_log.set(steps)
    latest.update(name=name or UNKNOWN, steps=steps)


@asynccontextmanager
async def step(who: str, doing: str) -> AsyncIterator[Entry]:
    entry: Entry = {"who": who, "doing": doing, "result": None}
    box_log.get([]).append(entry)
    await asyncio.sleep(STEP_SECONDS)
    try:
        yield entry
    except ResearchError as error:
        entry["result"] = str(error)
        raise


def recognize(photo: bytes) -> dict[str, Any]:
    with Image.open(io.BytesIO(photo)) as image:
        if title := image.info.get("comment", b"").decode():
            return next((box for box in GARAGE_BOXES if box["title"] == title), UNREADABLE)
        corner = image.convert("RGB").resize((9, 9)).crop((0, 0, 1, 1)).tobytes()
    found = min(BOXES.values(), key=lambda box: dist(corner, ImageColor.getrgb(box["color"])))
    close = dist(corner, ImageColor.getrgb(found["color"])) < 40
    return found if close else {"title": "Sample Product"}


async def pretend_label(photos: Sequence[bytes]) -> Label:
    box = recognize(photos[0])
    name = None if box.get("unknown") else box["title"]
    start_log(name)
    async with step("Haiku", "Reading the label") as entry:
        entry["result"] = f"Found {name}" if name else "Can't tell. You type the name"
    return Label(product=name, condition=Condition(box.get("condition", "new")))


async def logged_describe(item_id: uuid.UUID, box: Box) -> Findings:
    read = [entry for entry in box_log.get([]) if entry["doing"] == "Reading the label"]
    start_log(box.facts["product_name"], read)
    return await describe(item_id, box)


async def pretend_listing(facts: dict[str, str | None], *, search_web: bool = False) -> Listing:
    name = facts["product_name"] or ""
    doing = "Searching the web for what's missing" if search_web else "Writing the listing"
    async with step("Haiku", doing) as entry:
        entry["result"] = f"Search eBay sales for “{name}”"
    return Listing(
        product=name,
        search=name,
        title=name,
        paragraphs=["Sample description.", "This text is made up. Claude didn't write it."],
        category_path=sample_box(name).get("category"),
        brand=name.split()[0],
        item_type=sample_box(name).get("type", "Sample"),
    )


async def pretend_size(facts: dict[str, str | None]) -> Parcel:
    pounds = 2 + len(facts["product_name"] or "") % 5
    async with step("Haiku", "Looking up the weight and size") as entry:
        entry["result"] = f"{pounds} pounds, 12 by 9 by 6 inches"
    return Parcel(
        weight=pounds,
        weight_unit="lb",
        sides=[12, 9, 6],
        side_unit="in",
        is_packed=True,
        is_exact=pounds > 3,
        url="https://example.com/sample",
    )


async def pretend_fields(_: Listing, rules: CategoryRules, **__: object) -> dict[str, str | None]:
    if not rules.required:
        return {}
    async with step("Haiku", "Filling in the fields eBay requires") as entry:
        filled: dict[str, str | None] = {n: rules.suggestions[n][0] for n in rules.required}
        entry["result"] = ", ".join(filled)
    return filled


async def pretend_recent_sales(search: str, _: Condition) -> list[Comparable]:
    prices = sample_box(search)["prices"]
    sales = [sample_sale(search, price, days) for days, price in enumerate(prices, 3)]
    async with step("SoldComps", "Fetching sales from the last 90 days") as entry:
        entry["result"] = f"{len(sales) + 1} sales"
    return [*sales, sample_sale(f"{search} (for parts)", 9, 8)]


async def pretend_older_sales(search: str, _: Condition) -> list[Comparable]:
    async with step("CompsAPI", "Too few sales. Fetching the last 3 years") as entry:
        entry["result"] = "1 sale"
    return [sample_sale(f"{search} (broken, for parts)", 12, 400)]


async def pretend_live_listings(search: str, _: Condition) -> tuple[list[Comparable], int]:
    async with step("CompsAPI", "Fetching listings for sale now") as entry:
        entry["result"] = "None for sale"
    return [], 0


async def pretend_matching(item: dict[str, str | None], comparables: list[Comparable]) -> None:
    if not comparables:
        return
    async with step("Haiku", "Checking for bad matches") as entry:
        for comparable in comparables:
            if "for parts" in comparable.title:
                comparable.used, comparable.reason = False, "For parts"
        good = sum(c.used for c in comparables)
        entry["result"] = f"Kept {good}, removed {len(comparables) - good} sold for parts"


async def pretend_search(*_: object) -> list[WebListing]:
    async with step("Haiku", "Searching the web for prices") as entry:
        entry["result"] = "Nothing found"
    return []


async def pretend_price(
    item: dict[str, str | None], comparables: Sequence[Comparable], *_: object, **__: object
) -> PriceDecision:
    prices = [c.total_price for c in comparables if c.used]
    doing = f"Deciding the price from {len(prices)} good sales, ${min(prices)} to ${max(prices)}"
    async with step("Haiku", doing) as entry:
        if sample_box(item["product"] or "").get("fails"):
            raise ResearchError("Claude is busy right now.")
        price = median(prices)
        entry["result"] = f"Market price ${price}"
    return PriceDecision(
        reasoning="Sample reasoning. This price is made up. Claude didn't pick it.",
        price=float(price),
        confident=True,
    )


patch.multiple(
    research,
    describe=logged_describe,
    read_label=pretend_label,
    write_listing=pretend_listing,
    fill_fields=pretend_fields,
    measure_box=pretend_size,
    recent_sales=pretend_recent_sales,
    older_sales=pretend_older_sales,
    live_listings=pretend_live_listings,
    mark_bad_matches=pretend_matching,
    search_prices=pretend_search,
    decide_price=pretend_price,
).start()


def pretend_email(request: Request) -> str:
    return request.cookies.get("email", YOU)


def pretend_invite(email: str) -> bool:
    start_log(f"Invite for {email}")
    box_log.get().append(
        {"who": "Email", "doing": f"Pretend invite to {email}", "result": "Log in as them above"}
    )
    return True


patch.multiple(exports, goes_live=lambda: True, LIVE_ACTION="TestApp").start()
patch.multiple(garages, goes_live=lambda: True, send_invite=pretend_invite).start()
patch.multiple(members, send_invite=pretend_invite).start()
api.dependency_overrides[signed_in_email] = pretend_email


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    worker = asyncio.create_task(run_worker())
    yield
    worker.cancel()


app = FastAPI(lifespan=lifespan, openapi_url=None)
app.mount("/api", api)
app.mount("/demo", StaticFiles(directory=STATIC))
web = httpx.AsyncClient(base_url="http://127.0.0.1:3101", timeout=30)


@app.middleware("http")
async def always_check_for_changes(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    response = await call_next(request)
    if request.url.path.startswith(("/demo", "/phone")):
        response.headers["cache-control"] = "no-cache"
    return response


@app.get("/phone")
def phone() -> FileResponse:
    return FileResponse(STATIC / "phone.html")


@app.get("/activity")
def activity() -> dict[str, Any]:
    with Session(get_engine()) as session:
        people = session.scalars(select(Member.email).distinct().order_by(Member.email)).all()
    return {**latest, "people": people}


@app.post("/reset", status_code=204)
def reset(boxes: bool = False) -> None:
    latest.update(name=None, steps=[])
    with get_engine().begin() as connection:
        connection.execute(text("TRUNCATE garages, rate_limits, spans CASCADE"))
    shutil.rmtree(settings.photo_dir, ignore_errors=True)
    if boxes:
        with Session(get_engine()) as session:
            fill(session)


@app.get("/{path:path}")
async def web_page(request: Request) -> Response:
    target = f"{request.scope['raw_path'].decode()}?{request.url.query}"
    headers = {k: v for k, v in request.headers.items() if k not in ("host", "accept-encoding")}
    try:
        page = await web.get(target, headers=headers)
    except httpx.ConnectError:
        return Response("Still starting. Refresh in a few seconds.", 503)
    content = page.content
    is_page = page.headers.get("content-type", "").startswith("text/html")
    if is_page and request.url.path != "/":
        content = content.replace(b"<head>", SCRIPTS, 1)
    kept = {name: page.headers[name] for name in PAGE_HEADERS if name in page.headers}
    return Response(content, page.status_code, kept)


if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
    with Session(get_engine()) as session:
        is_new = session.scalar(select(Garage.id).limit(1)) is None
    if is_new:
        reset(boxes=True)
    print("\nTest app: http://localhost:3100/phone\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=3100, log_level="warning")
