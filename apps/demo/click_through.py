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


def take_photo(app: Frame) -> None:
    see(app, "Photograph the box")
    app.page.wait_for_timeout(200)
    app.get_by_text("Take photo").click()
    see(app, "Looks good?")


def save_box(app: Frame) -> None:
    app.get_by_role("button", name="Next", exact=True).click()
    see(app, "Box saved")


def scan(app: Frame, title: str) -> None:
    pick_box(app, title)
    take_photo(app)
    save_box(app)


def choose(app: Frame, option: str) -> None:
    app.locator(FILTER_BUTTON).click()
    app.locator("#filter-menu").get_by_role("button", name=option).click()
    expect(app.locator("#filter-menu")).to_be_hidden()


def open_item(app: Frame, show: str, name: str) -> None:
    app.goto(f"{URL}/boxes?show={show}")
    app.locator("tbody a", has_text=name).first.click()
    expect(app.get_by_label("Your own price")).to_be_visible()


def prices(app: Frame) -> list[float]:
    cells = app.locator("tbody tr").get_by_role("cell").filter(visible=True)
    texts = [text for text in cells.all_text_contents() if re.fullmatch(r"\$[\d.]+|\W", text)]
    return [float(text[1:] or "nan") for text in texts]


def check_scanning(app: Frame) -> None:
    with step(app, "a box scans by itself and starts as New sealed"):
        app.get_by_role("link", name="Scan").click()
        expect(app.get_by_label("Type")).to_have_value("new")
        pick_box(app, "Sony")
        see(app, "Photograph the box")
    with step(app, "take, retake and save a photo"):
        take_photo(app)
        button(app, "Retake photo").click()
        take_photo(app)
        save_box(app)
    with step(app, "the same barcode still in view is ignored"):
        app.page.wait_for_timeout(1_500)
        see(app, "Box saved")
    with step(app, "a lost connection explains itself, and trying again saves the box"):
        app.get_by_label("Type").select_option("used")
        pick_box(app, "LEGO")
        take_photo(app)
        app.page.route("**/photos", lambda route: route.abort())
        app.get_by_role("button", name="Next", exact=True).click()
        see(app, re.compile("not saved"))
        app.page.unroute("**/photos")
        button(app, "Try again").click()
        see(app, "Box saved")
        app.get_by_label("Type").select_option("new")
    with step(app, "scan boxes whose research will fail or find little"):
        scan(app, "Obscure")
        scan(app, "Vintage")
    with step(app, "skip the photo"):
        pick_box(app, "Nintendo")
        see(app, "Photograph the box")
        button(app, "Skip photo").click()
        see(app, "Box saved")
    with step(app, "a box you already have is pointed out"):
        pick_box(app, "Sony")
        see(app, "You already have this one")
        button(app, "Cancel").click()
    with step(app, "a mistyped barcode is explained"):
        button(app, "Type barcode").click()
        app.get_by_label("Barcode").fill("123")
        button(app, "Add box").click()
        see(app, re.compile("doesn.t look right"))


def check_blocked_camera(app: Frame) -> None:
    with step(app, "a blocked camera is explained"):
        app.page.evaluate("window.box = undefined")
        app.evaluate(
            """() => {
              const { getUserMedia } = navigator.mediaDevices;
              window.unblock = () => (navigator.mediaDevices.getUserMedia = getUserMedia);
              navigator.mediaDevices.getUserMedia = async () => {
                throw new DOMException("", "NotAllowedError");
              };
            }"""
        )
        app.page.wait_for_timeout(1_300)
        button(app, "Use camera").click()
        see(app, re.compile("Allow the camera"))
    with step(app, "a photo without a barcode is explained"):
        with app.page.expect_file_chooser() as chooser:
            app.get_by_text("Photo of barcode").click()
        chooser.value.set_files(DEMO / "static/samples/883049440118.jpg")
        see(app, "No barcode found")
    with step(app, "without the live camera, photos still add a box"):
        app.page.evaluate("window.box = '883049440118'")
        app.get_by_text("Photo of barcode").click()
        take_photo(app)
        save_box(app)
    with step(app, "the camera works again once allowed"):
        app.evaluate("window.unblock()")
        button(app, "Try camera again").click()
        expect(app.locator("video")).to_be_visible()


def check_unnamed_box(app: Frame) -> None:
    with step(app, "a box nobody can identify asks for the product while scanning"):
        see(app, re.compile("Couldn.t identify 036000291117"), RESEARCH_MS)
        app.get_by_role("link", name="the product?").click()
        see(app, re.compile("What.s the product"))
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
        for option in ("Research failed", "To approve"):
            choose(app, option)
            label = app.locator(FILTER_BUTTON).inner_text()
            count = re.fullmatch(rf"{option} \((\d+)\) · Lowest price", label)
            assert count, label
            expect(app.locator("tbody tr")).to_have_count(int(count[1]))
    with step(app, "a filter survives opening a box and going back"):
        choose(app, "To approve")
        app.locator("tbody a", has_text="LEGO").click()
        see(app, "Price research")
        app.get_by_role("link", name="Back").click()
        see(app, "Select all")


def check_item(app: Frame) -> None:
    with step(app, "the type chosen while scanning was saved"):
        open_item(app, "all", "LEGO")
        expect(app.get_by_label("Condition")).to_have_value("used")
    with step(app, "a discount changes the price"):
        app.get_by_label("Discount").fill("30")
        button(app, "Save changes").click()
        see(app, "$105")
    with step(app, "a price that isn't a number is explained"):
        app.get_by_label("Your own price").fill("abc")
        button(app, "Save changes").click()
        see(app, re.compile("own price as a number"))
    with step(app, "deleting your own price, then approving, leaves nothing unsaved"):
        app.get_by_label("Your own price").fill("")
        button(app, "Approve").or_(button(app, "Save and approve")).first.click()
        see(app, re.compile("^Approved"))
        expect(app.get_by_text("Not saved yet")).to_have_count(0)
        expect(app.get_by_role("button", name="Save")).to_have_count(0)
    with step(app, "a box with a skipped photo still gets priced"):
        open_item(app, "all", "Nintendo")
        title = app.get_by_role("textbox", name="Title")
        expect(title).to_have_value("Nintendo Switch Pro Controller", timeout=RESEARCH_MS)
    with step(app, "pick a missing category and approve"):
        see(app, re.compile("Needs a category"))
        app.get_by_role("textbox", name="Category").fill("controllers")
        button(app, "Video Game").click()
        button(app, "Save and approve").click()
        see(app, re.compile("^Approved"))
    with step(app, "failed research works again with a hint"):
        open_item(app, "research_failed", "Obscure")
        see(app, re.compile("Claude is busy"))
        app.get_by_label("Hint").fill("small gadget")
        expect(app.get_by_role("textbox", name="Title")).to_have_value("Obscure Gadget")
        button(app, "Research again").click()
        see(app, "$26.40", RESEARCH_MS)
    with step(app, "the reasoning and the listings behind a price are shown"):
        see(app, re.compile("Sample reasoning"))
        app.get_by_text("Listings behind the price (3 counted, 1 not)").click()
        see(app, re.compile("Sample sales · Sold .* · For parts"))
    with step(app, "researching again keeps the earlier research"):
        app.get_by_text("Wrong price or product? Try again").click()
        app.get_by_label("Hint").fill("red gadget")
        button(app, "Research again").click()
        earlier = app.get_by_text("Earlier research (1)")
        expect(earlier).to_be_visible(timeout=RESEARCH_MS)
        earlier.click()
        see(app, re.compile("Market price \\$"))


def check_selling(app: Frame) -> None:
    with step(app, "select all and approve from Home"):
        app.goto(f"{URL}/boxes?show=awaiting_approval")
        app.get_by_label("Select all").check()
        button(app, "Approve 1 item").click()
        see(app, re.compile("Approved 1 item"))
    with step(app, "export a file, then download it again"):
        app.goto(f"{URL}/boxes?show=approved")
        with app.page.expect_download() as first:
            button(app, "Export 3 items").click()
        app.get_by_role("link", name="How to upload it").click()
        with app.page.expect_download() as second:
            button(app, "Download again").click()
        assert first.value.path().read_bytes() == second.value.path().read_bytes()
    with step(app, "mark a box listed, sold and shipped"):
        open_item(app, "exported", "LEGO")
        for status in ("listed", "sold", "shipped"):
            button(app, f"Mark as {status}").click()
        see(app, re.compile("^Shipped"))
    with step(app, "mark a box rejected by eBay, then archive it"):
        open_item(app, "exported", "Nintendo")
        button(app, "eBay rejected").click()
        expect(button(app, "Approve")).to_be_visible()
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
        for column in ("Name", "Price", "make", "Status", "Added"):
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
        expect(app.get_by_label("Your own price")).to_be_visible()
    with step(app, "desktop: type a barcode and upload a photo"):
        app.get_by_role("link", name="Scan").click()
        app.get_by_label("Barcode").fill("012345678905")
        button(app, "Add box").click()
        with app.page.expect_file_chooser() as chooser:
            app.get_by_text("Upload photo").click()
        chooser.value.set_files(DEMO / "static/samples/027242919112.jpg")
        save_box(app)


def check_simulation(page: Page, app: Frame) -> None:
    with step(app, "the simulation shows every step up to the price"):
        if app is page.main_frame:
            page.get_by_text(re.compile("What.s happening")).click()
        page.get_by_role("button", name="Simulate a box").click()
        for text in ("Looking up barcode", "Writing the listing", "Fetching sales", "bad matches"):
            see(page.main_frame, re.compile(text), RESEARCH_MS)
        see(page.main_frame, "Market price $205", RESEARCH_MS)
        see(app, "$174.25", RESEARCH_MS)


def check_homepage(page: Page) -> None:
    with step(page.main_frame, "the homepage links to the demo and refuses sign-ups"):
        expect(page.get_by_role("link", name="Try the demo")).to_have_attribute(
            "href", re.compile("/phone$")
        )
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
        check_blocked_camera(phone)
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
