import io
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from evals.judge import LISTING_PROMPT, ListingVerdict
from evals.prices import is_fair, price_once, report
from garage_ebay.services import claude
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import write_listing


def draw_box(text: str) -> bytes:
    image = Image.new("RGB", (1000, 800), "#c9a26b")
    ImageDraw.Draw(image).multiline_text(
        (80, 80), text, fill="black", font=ImageFont.load_default(size=64), spacing=24
    )
    photo = io.BytesIO()
    image.save(photo, "JPEG")
    return photo.getvalue()


async def check_listing(case: dict[str, Any]) -> bool:
    expected = case["listing"]
    facts = {
        "product_name": expected["barcode_name"],
        "condition": case["condition"],
        "owner_hint": None,
    }
    listing = await write_listing([draw_box(expected["photo_text"])], facts)
    comparison = {
        "facts": {**facts, "photo_text": expected["photo_text"]},
        "example": {"title": expected["title"], "description": expected["description"]},
        "written": {"title": listing.title, "description": listing.paragraphs},
    }
    verdict = await claude.ask(claude.SONNET, ListingVerdict, LISTING_PROMPT, comparison)
    _, decision = await price_once(case, listing.product or "")
    results = {
        "title": verdict.title_accurate and len(listing.title) <= 80,
        "description": verdict.description_accurate,
        "category": match_category(listing.category_path or "")
        == match_category(expected["category"]),
        "price": is_fair(case, decision.price),
    }
    return report(
        f"Whole listing: {case['product']}",
        results,
        f"Title: {listing.title}",
        f"Category: {listing.category_path}",
        f"Price: {decision.price}",
        f"Judge: {verdict.explanation}",
    )
