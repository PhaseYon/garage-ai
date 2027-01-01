import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from PIL import Image
from playwright.sync_api import sync_playwright

URL = "http://localhost:3100"
PICTURES = Path(__file__).resolve().parents[1] / "web/app/pictures"
SCREENS = {"computer": (1280, 1000), "phone": (384, 800)}
PROBLEMS = {"scanned", "failed", "ended"}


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


def main() -> None:
    refill()
    delete_problems()
    PICTURES.mkdir(exist_ok=True)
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
                picture.save(PICTURES / f"{name}.webp", quality=82, method=6)
        browser.close()
    refill()


main()
