import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from PIL import Image
from playwright.sync_api import Browser, sync_playwright

URL = "http://localhost:3100"
APP = Path(__file__).resolve().parents[1] / "web/app"
SCREENS = {"computer": (1280, 1000), "phone": (384, 800)}
PROBLEMS = {"scanned", "failed", "ended"}
LINK_PREVIEW = """
  .floating, .demo-phone > span, [aria-label=Demo] ol, ol + div { display: none !important; }
  [aria-label=Demo] { position: fixed; inset: 0; z-index: 1; border-radius: 0; }
  [aria-label=Demo] h2 { font-size: 3.75rem; line-height: 4.25rem; }
  [aria-label=Demo] h2 + p { max-width: none; font-size: 1.375rem; }
  .demo-phone { zoom: 1 !important; align-items: center; }
"""


def refill() -> None:
    httpx.post(f"{URL}/reset", params={"boxes": True}, timeout=60).raise_for_status()


def has_problem(box: dict[str, Any]) -> bool:
    is_late = box["status"] == "sold" and datetime.fromisoformat(box["sold_at"]) < datetime.now(
        UTC
    ) - timedelta(days=3)
    return is_late or box["status"] in PROBLEMS or box["research_state"] != "ready"


def delete_problems() -> None:
    boxes = httpx.get(f"{URL}/api/items").raise_for_status().json()
    ids = [box["id"] for box in boxes if has_problem(box)]
    httpx.post(f"{URL}/api/items/delete", json={"ids": ids}).raise_for_status()


def take_link_preview(browser: Browser) -> None:
    page = browser.new_page(viewport={"width": 1200, "height": 630}, reduced_motion="reduce")
    page.goto(URL)
    demo = page.get_by_role("region", name="Demo")
    demo.get_by_role("button", name="Price").dispatch_event("click")
    for ours, theirs in (("h1", "h2"), ("h1 + p", "h2 + p")):
        words = page.locator(ours).inner_text()
        demo.locator(theirs).evaluate("(line, words) => (line.textContent = words)", words)
    page.add_style_tag(content=LINK_PREVIEW)
    page.wait_for_timeout(500)
    page.screenshot(path=APP / "opengraph-image.png")


def main() -> None:
    refill()
    delete_problems()
    with sync_playwright() as playwright:
        browser = playwright.firefox.launch()
        today = datetime.now()
        month_end = today.replace(day=1, hour=20) - timedelta(days=1)
        for name, (width, height) in SCREENS.items():
            page = browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=2,
                reduced_motion="reduce",
            )
            if today.day < 15:
                page.clock.set_fixed_time(month_end)
            page.goto(f"{URL}/boxes")
            page.get_by_role("heading", name="Next up").wait_for()
            page.wait_for_load_state("networkidle")
            page.add_style_tag(content=".floating { display: none !important; }")
            page.wait_for_timeout(1_500)
            with Image.open(io.BytesIO(page.screenshot())) as picture:
                picture.save(APP / f"pictures/{name}.webp", quality=82, method=6)
        take_link_preview(browser)
        browser.close()
    refill()


main()
