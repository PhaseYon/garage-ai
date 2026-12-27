import asyncio
import json
import shutil
from collections.abc import Sequence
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
RESEARCH_SECONDS = 5
PAGE_HEADERS = ("content-type", "cache-control", "location", "vary")

settings = get_settings()
settings.database_url = (
    make_url(settings.database_url)
    .set(database="garage_ebay_demo")
    .render_as_string(hide_password=False)
)
settings.photo_dir = Path(__file__).parent / "data/photos"
settings.anthropic_api_key = settings.soldcomps_api_key = settings.compsapi_api_key = None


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


async def pretend_lookup(upc: str) -> str | None:
    box = BOXES.get(upc, {"title": "Sample Product"})
    return None if box.get("unknown") else box["title"]


async def pretend_listing(_: Sequence[bytes], facts: dict[str, str | None]) -> Listing:
    await asyncio.sleep(RESEARCH_SECONDS / 2)
    name = facts["product_name"]
    return Listing(
        box_text="",
        product=name,
        search=name,
        title=name or "",
        paragraphs=["Sample description.", "This text is made up. Claude didn't write it."],
        category_path=sample_box(name or "").get("category"),
    )


async def pretend_recent_sales(search: str, _: Condition) -> list[Comparable]:
    prices = sample_box(search)["prices"]
    sales = [sample_sale(search, price, days) for days, price in enumerate(prices, 3)]
    return [*sales, sample_sale(f"{search} (for parts)", 9, 8)]


async def pretend_older_sales(search: str, _: Condition) -> list[Comparable]:
    return [sample_sale(f"{search} (broken, for parts)", 12, 400)]


async def pretend_live_listings(*_: object) -> tuple[list[Comparable], int]:
    return [], 0


async def pretend_matching(_: dict[str, str | None], comparables: list[Comparable]) -> None:
    for comparable in comparables:
        if "for parts" in comparable.title:
            comparable.used, comparable.reason = False, "For parts"


async def pretend_price(
    item: dict[str, str | None], comparables: Sequence[Comparable], _: int | None
) -> PriceDecision:
    await asyncio.sleep(RESEARCH_SECONDS / 2)
    if sample_box(item["product"] or "").get("fails") and not item["owner_hint"]:
        raise ResearchError("Claude is busy right now. Try again in a minute.")
    return PriceDecision(
        reasoning="Sample reasoning. This price is made up. Claude didn't pick it.",
        price=float(median(c.total_price for c in comparables if c.used)),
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


@app.post("/reset", status_code=204)
def reset() -> None:
    with get_engine().begin() as connection:
        connection.execute(text("TRUNCATE items, exports, preferences CASCADE"))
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
    if page.headers.get("content-type", "").startswith("text/html"):
        content = content.replace(b"<head>", b'<head><script src="/demo/camera.js"></script>', 1)
    kept = {name: page.headers[name] for name in PAGE_HEADERS if name in page.headers}
    return Response(content, page.status_code, kept)


if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
    print("\nTest app: http://localhost:3100/phone\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=3100, log_level="warning")
