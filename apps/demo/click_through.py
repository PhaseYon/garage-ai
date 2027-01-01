import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Error, Frame, Locator, Page, expect, sync_playwright

URL = "http://localhost:3100"
DEMO = Path(__file__).resolve().parent
FAILURE = DEMO / "data/failure.png"
RESEARCH_MS = 20_000
FILTER_BUTTON = "main [popovertarget=filter-menu]:not([aria-pressed])"

CAMERA_SHOWS_A_BOX = """() => {
  const canvas = Object.assign(document.createElement("canvas"), { width: 64, height: 1 });
  const context = canvas.getContext("2d");
  context.drawImage(document.querySelector("video"), 0, 0, 64, 1);
  const { data } = context.getImageData(0, 0, 64, 1);
  return new Set(data).size > 5;
}"""

NO_FLASHLIGHT = """() => {
  const open = navigator.mediaDevices.getUserMedia;
  navigator.mediaDevices.getUserMedia = async (wanted) => {
    const stream = await open(wanted);
    stream.getVideoTracks()[0].getCapabilities = () => ({});
    return stream;
  };
}"""

steps = 0
browser_errors: list[str] = []


@contextmanager
def step(app: Frame, name: str) -> Iterator[None]:
    global steps
    try:
        yield
        width = app.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert width <= 0, f"the page scrolls sideways by {width}px"
    except (AssertionError, Error) as error:
        FAILURE.parent.mkdir(exist_ok=True)
        app.page.screenshot(path=FAILURE)
        sys.exit(f"FAIL {name}\n\n{error}\n\nScreenshot: {FAILURE}")
    steps += 1
    print(f"ok   {name}")


def button(app: Frame, name: str) -> Locator:
    return app.get_by_role("button", name=name).first


def see(app: Frame, text: str | re.Pattern[str], timeout: float = 8_000) -> None:
    expect(app.get_by_text(text).filter(visible=True).first).to_be_visible(timeout=timeout)


def pick_box(app: Frame, title: str) -> None:
    app.page.locator("#boxes button", has_text=title).click()


def take_photo(app: Frame, title: str) -> None:
    see(app, title)
    app.page.wait_for_timeout(200)
    app.get_by_text("Take photo").click()
    expect(button(app, "Next")).to_be_visible()


def next_photo(app: Frame) -> None:
    app.get_by_role("button", name="Next", exact=True).click()


def take_label(app: Frame) -> None:
    app.page.wait_for_function("window.box")
    take_photo(app, "Photograph the label")
    next_photo(app)


def reopen_scan(app: Frame) -> None:
    app.get_by_role("link", name="Home").click()
    app.page.wait_for_timeout(1_300)
    app.get_by_role("link", name="Scan").click()


def save_box(app: Frame) -> None:
    next_photo(app)
    see(app, re.compile("Last box saved"))


def scan(app: Frame, title: str) -> None:
    pick_box(app, title)
    take_label(app)
    take_photo(app, "Photograph the closed box")
    save_box(app)


def choose(app: Frame, option: str) -> None:
    app.locator(FILTER_BUTTON).click()
    app.locator("#filter-menu").get_by_role("button", name=option).click()
    expect(app.locator("#filter-menu")).to_be_hidden()


def open_item(app: Frame, show: str, name: str) -> None:
    app.goto(f"{URL}/boxes?show={show}")
    app.locator("tbody a", has_text=name).first.click()
    see(app, "Price research")


def edit(app: Frame) -> None:
    app.get_by_role("button", name="Edit", exact=True).click()


def pick_category(app: Frame) -> None:
    app.get_by_role("textbox", name="Category").fill("controllers")
    button(app, "Video Game").click()


def save(app: Frame) -> None:
    app.get_by_role("button", name="Save", exact=True).click()
    expect(app.get_by_role("button", name="Edit", exact=True)).to_be_visible()


def prices(app: Frame) -> list[float]:
    cells = app.locator("tbody tr").get_by_role("cell").filter(visible=True)
    texts = [text for text in cells.all_text_contents() if re.fullmatch(r"\$[\d.]+|\W", text)]
    return [float(text[1:] or "nan") for text in texts]


def check_scanning(app: Frame) -> None:
    with step(app, "take, retake and keep a photo of the label"):
        app.get_by_role("link", name="Scan").click()
        pick_box(app, "Sony")
        app.page.wait_for_function("window.box")
        app.wait_for_function(CAMERA_SHOWS_A_BOX)
        take_photo(app, "Photograph the label")
        see(app, "Is the text sharp?")
        button(app, "Retake photo").click()
        take_photo(app, "Photograph the label")
    with step(app, "the flashlight stays on for the next label until it's switched off"):
        flashlight = button(app, "Flashlight")
        button(app, "Retake photo").click()
        flashlight.click()
        expect(flashlight).to_have_attribute("aria-pressed", "true")
        take_photo(app, "Photograph the label")
        expect(flashlight).to_be_hidden()
        button(app, "Add another").click()
        expect(flashlight).to_have_attribute("aria-pressed", "true")
        flashlight.click()
        expect(flashlight).to_have_attribute("aria-pressed", "false")
    with step(app, "add a second label photo to the same box"):
        see(app, "1 of up to 5 taken for this box.")
        take_photo(app, "Photograph another label")
        with app.page.expect_response("**/scan") as scanned:
            next_photo(app)
        assert len(scanned.value.json()["labels"]) == 2
    with step(app, "research starts before the photo of the closed box"):
        see(app.page.main_frame, "Reading the label")
        see(app, "Photograph the closed box")
    with step(app, "a photo of the closed box finishes it"):
        take_photo(app, "Photograph the closed box")
        see(app, "Good for the listing?")
        save_box(app)
    with step(app, "a lost connection explains itself, and trying again saves the box"):
        pick_box(app, "LEGO")
        app.page.route("**/api/items/**", lambda route: route.abort())
        take_label(app)
        see(app, re.compile("Box not saved"))
        app.page.unroute("**/api/items/**")
        button(app, "Try again").click()
        expect(button(app, "Try again")).to_be_hidden()
        app.page.route("**/photos", lambda route: route.abort())
        take_photo(app, "Photograph the closed box")
        next_photo(app)
        see(app, re.compile("Photo not saved"))
        app.page.unroute("**/photos")
        button(app, "Try again").click()
        see(app, re.compile("Last box saved"))
    with step(app, "scan boxes whose research will fail or find little"):
        scan(app, "Obscure")
        scan(app, "Vintage")
    with step(app, "skip the photo of the closed box"):
        pick_box(app, "Nintendo")
        take_label(app)
        button(app, "Skip photo").click()
        see(app, re.compile("Last box saved"))
    with step(app, "without flashlight control, the button opens the phone's own camera"):
        app.evaluate(NO_FLASHLIGHT)
        reopen_scan(app)
        flashlight.click()
        expect(button(app, "Next")).to_be_visible()
        expect(app.locator("video")).to_have_count(0)
    with step(app, "the phone's own camera stays on for the next label"):
        button(app, "Add another").click()
        expect(flashlight).to_have_attribute("aria-pressed", "true")
        take_photo(app, "Photograph another label")
        expect(app.locator("video")).to_have_count(0)
    with step(app, "leaving the scan screen brings the live camera back"):
        reopen_scan(app)
        expect(flashlight).to_have_attribute("aria-pressed", "false")
        expect(app.locator("video")).to_have_count(1)
    with step(app, "without the live camera, the phone's own camera adds a box"):
        app.evaluate("() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(); }")
        reopen_scan(app)
        expect(app.locator("video")).to_have_count(0)
        scan(app, "KitchenAid")


def check_unnamed_box(app: Frame) -> None:
    with step(app, "a box nobody can identify asks for the product while scanning"):
        see(app, re.compile("Couldn.t identify a box"), RESEARCH_MS)
        app.get_by_role("link", name="the product?").click()
        see(app, re.compile("What.s the product"))
        expect(app.get_by_role("img", name="Label")).to_be_visible()
        expect(button(app, "Find price")).to_be_disabled()
    with step(app, "naming the product starts the pricing"):
        app.get_by_label("Product name").fill("Vintage Radio")
        button(app, "Find price").click()
        see(app, "$28", RESEARCH_MS)
        see(app, re.compile("Low confidence"))


def check_home(app: Frame) -> None:
    with step(app, "Home lists every box, newest first"):
        app.get_by_role("link", name="Home").click()
        expect(app.locator("tbody tr")).to_have_count(6)
        see(app, "Research failed", RESEARCH_MS)
        see(app, "$38.40", RESEARCH_MS)
        names = app.locator("tbody a").all_text_contents()
        assert "KitchenAid" in names[0] and "Sony" in names[-1], names
    with step(app, "sort by price, with unpriced boxes last"):
        for option, descending in (("Highest price", True), ("Lowest price", False)):
            choose(app, option)
            shown = prices(app)
            assert shown[:5] == sorted(shown[:5], reverse=descending), shown
            assert all(price != price for price in shown[5:]), shown
    with step(app, "filters show their count and keep the sorting"):
        for option in ("Research failed", "Ready to export"):
            choose(app, option)
            label = app.locator(FILTER_BUTTON).inner_text()
            count = re.fullmatch(rf"{option} \((\d+)\) · Lowest price", label)
            assert count, label
            expect(app.locator("tbody tr")).to_have_count(int(count[1]))
    with step(app, "a filter survives opening a box and going back"):
        choose(app, "Ready to export")
        app.locator("tbody a", has_text="LEGO").click()
        see(app, "Price research")
        app.get_by_role("link", name="Back").click()
        see(app, re.compile(r"Ready to export \("))


def check_item(app: Frame) -> None:
    with step(app, "the condition on the label was saved"):
        open_item(app, "all", "LEGO")
        see(app, "Used")
    with step(app, "a discount changes the price"):
        edit(app)
        app.get_by_label("Discount").fill("30")
        save(app)
        see(app, "$105")
    with step(app, "a price that isn't a number is explained"):
        edit(app)
        app.get_by_label("Your own price").fill("abc")
        app.get_by_role("button", name="Save", exact=True).click()
        see(app, re.compile("own price as a number"))
    with step(app, "cancel throws the changes away"):
        button(app, "Cancel").click()
        edit(app)
        expect(app.get_by_label("Your own price")).to_have_value("")
        button(app, "Cancel").click()
    with step(app, "a box with a skipped photo still gets priced"):
        open_item(app, "all", "Nintendo")
        see(app, "Nintendo Switch Pro Controller", RESEARCH_MS)
    with step(app, "adding the skipped photo and the missing category makes a box ready"):
        see(app, re.compile("Needs a category and a photo"), RESEARCH_MS)
        app.locator("input[type=file]").first.set_input_files(DEMO / "static/samples/nintendo.jpg")
        expect(button(app, "Delete photo 1")).to_be_visible()
        edit(app)
        pick_category(app)
        save(app)
        see(app, re.compile("^Ready to export"))
    with step(app, "a category that requires more fields asks for them"):
        edit(app)
        app.get_by_role("textbox", name="Category").fill("11197")
        save(app)
        see(app, re.compile("Needs “Compatible Brand”"))
        edit(app)
        app.get_by_label("Compatible Brand").fill("for hp")
        save(app)
        see(app, "For HP")
        see(app, re.compile("^Ready to export"))
    with step(app, "a box whose pricing failed is ready once you type a price and category"):
        open_item(app, "research_failed", "Obscure")
        see(app, re.compile("Claude is busy"))
        edit(app)
        app.get_by_label("Your own price").fill("26.40")
        pick_category(app)
        save(app)
        see(app, "$26.40")
        see(app, re.compile("^Ready to export"))
    with step(app, "the reasoning and the listings behind a price are shown"):
        open_item(app, "all", "LEGO")
        see(app, re.compile("Sample reasoning"))
        app.get_by_text("Listings behind the price (3 counted, 1 not)").click()
        see(app, re.compile("Sample sales · Sold .* · For parts"))


def check_selling(app: Frame) -> None:
    with step(app, "Export downloads every ready box, and the file downloads again"):
        app.goto(f"{URL}/boxes")
        with app.page.expect_download() as first:
            button(app, "Export").click()
        expect(button(app, "Nothing to export")).to_be_disabled()
        app.get_by_role("link", name="Exports").click()
        see(app, re.compile("Goes live"))
        see(app, "your scheduled listings")
        with app.page.expect_download() as second:
            button(app, "Download again").click()
        content = first.value.path().read_bytes()
        assert content == second.value.path().read_bytes()
        assert b"\r\nTestApp,GE-" in content
        assert b"\r\nAdd," not in content
    with step(app, "mark a box listed, sold and shipped"):
        open_item(app, "exported", "LEGO")
        for status in ("listed", "sold", "shipped"):
            button(app, f"Mark as {status}").click()
        see(app, re.compile("^Shipped"))
    with step(app, "mark a box rejected by eBay, then archive it"):
        open_item(app, "exported", "Nintendo")
        button(app, "eBay rejected").click()
        expect(button(app, "Export it again")).to_be_visible()
        button(app, "Archive").click()
        see(app, re.compile("^Archived"))
    with step(app, "bring an archived box back, then archive it again"):
        button(app, "Unarchive").click()
        see(app, re.compile("^Ready to export"))
        button(app, "Archive").click()
        see(app, re.compile("^Archived"))


def check_other_pages(app: Frame) -> None:
    discount = app.get_by_label("Default discount")
    with step(app, "save the default discount"):
        app.goto(f"{URL}/settings")
        discount.fill("15")
        button(app, "Save").click()
        expect(button(app, "Saved")).to_be_visible()
    with step(app, "an impossible discount is explained"):
        discount.fill("999")
        button(app, "Save").click()
        see(app, re.compile("whole number from 0 to 90"))
    with step(app, "wrong addresses are explained"):
        app.goto(f"{URL}/items/nope")
        see(app, "Item not found")
        app.goto(f"{URL}/nope")
        see(app, "Page not found")
    with step(app, "Home explains when the app can't be reached, and recovers"):
        app.page.route("**/api/**", lambda route: route.abort())
        app.goto(f"{URL}/boxes")
        see(app, re.compile("Can.t load your items"))
        app.page.unroute("**/api/**")
        button(app, "Try again").click()
        see(app, re.compile("before shipping"))


def check_desktop(app: Frame) -> None:
    app.goto(f"{URL}/boxes")
    with step(app, "desktop: the table shows every column"):
        for column in ("Name", "Price", "Category"):
            expect(app.get_by_role("columnheader", name=column)).to_be_visible()
    with step(app, "desktop: the filter menu opens under its button"):
        app.locator(FILTER_BUTTON).click()
        opener = app.locator(FILTER_BUTTON).bounding_box()
        menu = app.locator("#filter-menu").bounding_box()
        assert opener and menu
        assert 0 <= menu["y"] - opener["y"] - opener["height"] < 20, (opener, menu)
        app.page.keyboard.press("Escape")
    with step(app, "desktop: clicking anywhere on a row opens the box"):
        app.locator("tbody tr").first.get_by_role("cell").last.click(force=True)
        see(app, "Price research")
    with step(app, "desktop: type a product name instead of a photo"):
        app.get_by_role("link", name="Scan").click()
        expect(button(app, "Next")).to_be_disabled()
        app.get_by_label("Or type the product name").fill("Vintage Radio")
        button(app, "Next").click()
        button(app, "Skip photo").click()
        see(app, re.compile("Last box saved"))
    with step(app, "desktop: upload a label and a photo"):
        app.get_by_role("link", name="Scan").click()
        for name in ("sony-label", "sony"):
            with app.page.expect_file_chooser() as chooser:
                app.get_by_text("Upload photo").click()
            chooser.value.set_files(DEMO / f"static/samples/{name}.jpg")
            next_photo(app)
        see(app, re.compile("Last box saved"))


def check_simulation(page: Page, app: Frame) -> None:
    with step(app, "the simulation shows every step up to the price"):
        if app is page.main_frame:
            page.get_by_text(re.compile("What.s happening")).click()
        page.get_by_role("button", name="Simulate a box").click()
        for text in ("Reading the label", "Writing the listing", "Fetching sales", "bad matches"):
            see(page.main_frame, re.compile(text), RESEARCH_MS)
        see(page.main_frame, "Market price $205", RESEARCH_MS)
        see(app, "$174.25", RESEARCH_MS)


def check_homepage(page: Page) -> None:
    with step(page.main_frame, "the homepage demo plays from the photo to the live listing"):
        page.get_by_role("button", name="Start demo").click()
        for text in (
            re.compile("reads it and looks it up"),
            "653957-001",
            re.compile("sold for parts"),
            "$60",
            "Live on eBay",
        ):
            see(page.main_frame, text, RESEARCH_MS)
    with step(page.main_frame, "a visitor can jump to a step"):
        page.get_by_role("button", name="Price", exact=True).click()
        see(page.main_frame, re.compile("picks a fair price"))
    with step(page.main_frame, "the homepage refuses sign-ups"):
        page.get_by_role("button", name="Sign up").click()
        see(page.main_frame, re.compile("Not taking sign-ups"))


def open_page(browser: Browser, path: str) -> Page:
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(8_000)
    page.on("pageerror", lambda error: browser_errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(f"{URL}{path}")
    return page


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.firefox.launch()
        page = open_page(browser, "/phone")
        with page.expect_navigation():
            page.get_by_role("button", name="Reset test data").click()
        phone = page.frames[1]
        with step(phone, "reset leaves no boxes"):
            see(phone, "No boxes yet")
        check_scanning(phone)
        check_unnamed_box(phone)
        check_home(phone)
        check_item(phone)
        check_selling(phone)
        check_other_pages(phone)
        check_simulation(page, phone)
        desktop = open_page(browser, "/boxes")
        check_desktop(desktop.main_frame)
        check_simulation(desktop, desktop.main_frame)
        check_homepage(open_page(browser, "/"))
        browser.close()
    if browser_errors:
        sys.exit(f"Browser errors: {browser_errors}")
    print(f"\nAll {steps} steps passed.")


if __name__ == "__main__":
    main()
