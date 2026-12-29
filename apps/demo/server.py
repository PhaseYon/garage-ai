import asyncio
import json
import shutil
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any
from unittest.mock import patch

import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import make_url, text

from garage_ebay.config import get_settings
from garage_ebay.db import get_engine
from garage_ebay.main import app as api
from garage_ebay.main import lifespan
from garage_ebay.models import Condition
from garage_ebay.schemas import Comparable
from garage_ebay.services import research
from garage_ebay.services.claude import Listing, PriceDecision, ResearchError

STATIC = Path(__file__).parent / "static"
BOXES: dict[str, dict[str, Any]] = {
    box["upc"]: box for box in json.loads((STATIC / "boxes.json").read_text())
}
STEP_SECONDS = 1.5
UNKNOWN = "Unknown box"
SCRIPTS = (
    b'<head><script src="/demo/camera.js"></script>'
    b'<script type="module" src="/demo/activity.js"></script>'
)
PAGE_HEADERS = ("content-type", "cache-control", "location", "vary")

logs: dict[str, list[dict[str, str | None]]] = {}

settings = get_settings()
settings.database_url = (
    make_url(settings.database_url)
    .set(database="garage_ebay_demo")
    .render_as_string(hide_password=False)
)
settings.photo_dir = Path(__file__).parent / "data/photos"
settings.anthropic_api_key = settings.soldcomps_api_key = settings.compsapi_api_key = None
settings.sentry_dsn = settings.otel_exporter_otlp_endpoint = None
settings.auth = "local"


def sample_box(title: str) -> dict[str, Any]:
    return next((box for box in BOXES.values() if box["title"] == title), {"prices": [35]})


def sample_sale(title: str, price: int, days_ago: int) -> Comparable:
    return Comparable(
        title=title,
        url="https://example.com/sample",
        source="Sample sales",
        total_price=Decimal(price),
        sold_on=date.today() - timedelta(days=days_ago),
    )


def start_log(name: str | None, kept: Sequence[dict[str, str | None]] = ()) -> None:
    logs.pop(name or UNKNOWN, None)
    logs[name or UNKNOWN] = list(kept)


@asynccontextmanager
async def step(name: str | None, who: str, doing: str) -> AsyncIterator[dict[str, str | None]]:
    entry: dict[str, str | None] = {"who": who, "doing": doing, "result": None}
    logs.setdefault(name or UNKNOWN, []).append(entry)
    await asyncio.sleep(STEP_SECONDS)
    try:
        yield entry
    except ResearchError as error:
        entry["result"] = str(error)
        raise


async def pretend_lookup(upc: str) -> str | None:
    box = BOXES.get(upc, {"title": "Sample Product"})
    name = None if box.get("unknown") else box["title"]
    start_log(name)
    async with step(name, "UPCitemdb", f"Looking up barcode {upc}") as entry:
        entry["result"] = f"Found {name}" if name else "Not found. You type the name"
    return name


async def pretend_listing(facts: dict[str, str | None]) -> Listing:
    name = facts["product_name"] or ""
    start_log(name, [e for e in logs.get(name, []) if e["who"] == "UPCitemdb"])
    async with step(name, "Haiku", "Writing the listing") as entry:
        entry["result"] = f"Search eBay sales for “{name}”"
    return Listing(
        product=name,
        search=name,
        title=name,
        paragraphs=["Sample description.", "This text is made up. Claude didn't write it."],
        category_path=sample_box(name).get("category"),
    )


async def pretend_recent_sales(search: str, _: Condition) -> list[Comparable]:
    prices = sample_box(search)["prices"]
    sales = [sample_sale(search, price, days) for days, price in enumerate(prices, 3)]
    async with step(search, "SoldComps", "Fetching sales from the last 90 days") as entry:
        entry["result"] = f"{len(sales) + 1} sales"
    return [*sales, sample_sale(f"{search} (for parts)", 9, 8)]


async def pretend_older_sales(search: str, _: Condition) -> list[Comparable]:
    async with step(search, "CompsAPI", "Too few sales. Fetching the last 3 years") as entry:
        entry["result"] = "1 sale"
    return [sample_sale(f"{search} (broken, for parts)", 12, 400)]


async def pretend_live_listings(search: str, _: Condition) -> tuple[list[Comparable], int]:
    async with step(search, "CompsAPI", "Fetching listings for sale now") as entry:
        entry["result"] = "None for sale"
    return [], 0


async def pretend_matching(item: dict[str, str | None], comparables: list[Comparable]) -> None:
    if not comparables:
        return
    async with step(item["product"], "Haiku", "Checking for bad matches") as entry:
        for comparable in comparables:
            if "for parts" in comparable.title:
                comparable.used, comparable.reason = False, "For parts"
        good = sum(c.used for c in comparables)
        entry["result"] = f"Kept {good}, removed {len(comparables) - good} sold for parts"


async def pretend_price(
    item: dict[str, str | None], comparables: Sequence[Comparable], _: int | None
) -> PriceDecision:
    prices = [c.total_price for c in comparables if c.used]
    doing = f"Deciding the price from {len(prices)} good sales, ${min(prices)} to ${max(prices)}"
    async with step(item["product"], "Sonnet", doing) as entry:
        if sample_box(item["product"] or "").get("fails") and not item["owner_hint"]:
            raise ResearchError("Claude is busy right now. Try again in a minute.")
        price = median(prices)
        entry["result"] = f"Market price ${price}"
    return PriceDecision(
        reasoning="Sample reasoning. This price is made up. Claude didn't pick it.",
        price=float(price),
        web_listings=[],
    )


patch.multiple(
    research,
    lookup_product=pretend_lookup,
    write_listing=pretend_listing,
    recent_sales=pretend_recent_sales,
    older_sales=pretend_older_sales,
    live_listings=pretend_live_listings,
    mark_bad_matches=pretend_matching,
    decide_price=pretend_price,
).start()

app = FastAPI(lifespan=lifespan, openapi_url=None)
app.mount("/api", api)
app.mount("/demo", StaticFiles(directory=STATIC))
web = httpx.AsyncClient(base_url="http://127.0.0.1:3101", timeout=30)


@app.get("/phone")
def phone() -> FileResponse:
    return FileResponse(STATIC / "phone.html")


@app.get("/activity")
def activity() -> dict[str, Any]:
    name = next(reversed(logs), None)
    return {"name": name, "steps": logs.get(name or "", [])}


@app.post("/reset", status_code=204)
def reset() -> None:
    logs.clear()
    with get_engine().begin() as connection:
        connection.execute(text("TRUNCATE items, exports, preferences, spans CASCADE"))
    shutil.rmtree(settings.photo_dir, ignore_errors=True)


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
    print("\nTest app: http://localhost:3100/phone\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=3100, log_level="warning")
