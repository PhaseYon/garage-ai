import asyncio
import json
import shutil
from pathlib import Path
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
from garage_ebay.schemas import Comparable
from garage_ebay.services import research
from garage_ebay.services.claude import Draft, ResearchError

STATIC = Path(__file__).parent / "static"
BOXES = {box["upc"]: box for box in json.loads((STATIC / "boxes.json").read_text())}
RESEARCH_SECONDS = 5
PAGE_HEADERS = ("content-type", "cache-control", "location", "vary")

settings = get_settings()
settings.database_url = (
    make_url(settings.database_url)
    .set(database="garage_ebay_demo")
    .render_as_string(hide_password=False)
)
settings.photo_dir = Path(__file__).parent / "data/photos"
settings.anthropic_api_key = None


def sample_listing(title: str, price: int, used: bool, reason: str) -> Comparable:
    return Comparable.model_validate(
        {
            "title": title,
            "url": "https://example.com/sample",
            "source": "Sample shop",
            "total_price": price,
            "used": used,
            "reason": reason,
        }
    )


async def pretend_draft(_: list[bytes], facts: dict[str, str | None]) -> Draft:
    await asyncio.sleep(RESEARCH_SECONDS)
    box = BOXES.get(facts["barcode"], {"title": "Sample Product", "prices": [20, 25, 30]})
    if box.get("fails") and not facts["owner_hint"]:
        raise ResearchError("Claude is busy right now. Try again in a minute.")
    title = box["title"]
    return Draft(
        title=title,
        paragraphs=["Sample description.", "This text is made up. Claude didn't write it."],
        category_path=box.get("category"),
        comparables=[
            *(sample_listing(title, price, True, "Same product, new") for price in box["prices"]),
            sample_listing(f"{title} (for parts)", 9, False, "Broken, for parts"),
        ],
    )


async def no_lookup(_: str | None) -> None:
    return None


patch.multiple(research, draft_listing=pretend_draft, lookup_product=no_lookup).start()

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
