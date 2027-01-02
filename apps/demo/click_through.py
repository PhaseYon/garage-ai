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
DOUBLE_TAP_MS = 350
PANEL_LOADS_MS = 1_500
EXPORT_BUTTON = re.compile(r"^Export( \d+)?$")
CHANGE_BUTTON = re.compile("^(Mark .*|Select)$")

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

Text = str | re.Pattern[str]
Scope = Page | Frame | Locator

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


def button(scope: Scope, name: Text) -> Locator:
    return scope.get_by_role("button", name=name, exact=True).first


def press(scope: Scope, name: Text) -> None:
    button(scope, name).click()


def press_next(app: Frame, box: Locator, step: str) -> None:
    app.page.wait_for_timeout(DOUBLE_TAP_MS)
    press(box, step)


def link(scope: Scope, name: Text) -> Locator:
    return scope.get_by_role("link", name=name).first


def see(scope: Scope, text: Text, timeout: float = 8_000) -> None:
    expect(scope.get_by_text(text).filter(visible=True).first).to_be_visible(timeout=timeout)


def go(app: Frame, page: str) -> None:
    app.get_by_role("navigation", name="Pages").get_by_role("link", name=page).click()


def rows(app: Frame) -> Locator:
    return app.locator("#boxes li")


def row(app: Frame, text: Text) -> Locator:
    return app.locator("#boxes li", has_text=text).first


def names(app: Frame) -> list[str]:
    return app.locator("#boxes li .line-clamp-2:is(a)").all_text_contents()


def show_stage(app: Frame, stage: str) -> None:
    press(app.get_by_role("navigation", name="Stages"), re.compile(f"^{stage} "))


def open_box(app: Frame, name: str) -> None:
    app.goto(f"{URL}/boxes?q={name}")
    row(app, name).get_by_role("link", name=name).click()
    see(app, "The listing")


def menu(app: Frame, owner: Scope, choice: str) -> None:
    owner.get_by_role("button", name=re.compile("^More for")).first.click()
    app.locator("[popover]:popover-open").get_by_text(choice, exact=True).click()


def pick_box(app: Frame, title: str) -> None:
    app.page.locator("#boxes button", has_text=title).click()


def take_photo(app: Frame, title: str) -> None:
    see(app, title)
    app.page.wait_for_timeout(200)
    app.get_by_text("Take photo").click()
    expect(button(app, "Next")).to_be_visible()


def take_label(app: Frame) -> None:
    app.page.wait_for_function("window.box")
    take_photo(app, "Photograph the label")
    press(app, "Next")


def retake_label(app: Frame, sample: str) -> None:
    pick_box(app, sample)
    take_label(app)


def reopen_scan(app: Frame) -> None:
    go(app, "Home")
    app.page.wait_for_timeout(1_300)
    go(app, "Scan")


def write_number(app: Frame, number: int) -> None:
    see(app, "Write this number on the box")
    expect(app.locator("strong", has_text=re.compile(f"^{number}$"))).to_be_visible()
    app.page.wait_for_timeout(DOUBLE_TAP_MS)
    press(app, "Done")
    see(app, f"Marked with {number}")
    see(app, "Photograph the label")


def scan(app: Frame, title: str, number: int) -> None:
    pick_box(app, title)
    take_label(app)
    take_photo(app, "Photograph the closed box")
    press(app, "Next")
    write_number(app, number)


def pick_category(app: Frame) -> None:
    app.get_by_role("textbox", name="Category").fill("controllers")
    press(app, re.compile("Video Game"))


def check_first_run(app: Frame) -> None:
    with step(app, "an empty garage explains how it works"):
        app.page.wait_for_timeout(PANEL_LOADS_MS)
        press(app.page.main_frame, "Empty it")
        see(app, "Turn your first box into money")
        link(app, "Scan a box").click()
        see(app, "Photograph the label")


def check_scanning(app: Frame) -> None:
    flashlight = button(app, "Flashlight")
    with step(app, "pick the shelf that new boxes go to"):
        press(app, "Set a shelf")
        app.get_by_role("textbox", name="Shelf").fill("A3")
        press(app, "Use it")
        see(app, "Shelf A3")
    with step(app, "take, retake and keep a photo of the label"):
        pick_box(app, "Sony")
        app.page.wait_for_function("window.box")
        app.wait_for_function(CAMERA_SHOWS_A_BOX)
        take_photo(app, "Photograph the label")
        see(app, "Is the text sharp?")
        press(app, "Retake photo")
        take_photo(app, "Photograph the label")
    with step(app, "the flashlight stays on for the next label until it's switched off"):
        press(app, "Retake photo")
        flashlight.click()
        expect(flashlight).to_have_attribute("aria-pressed", "true")
        take_photo(app, "Photograph the label")
        expect(flashlight).to_be_hidden()
        press(app, "Add another")
        expect(flashlight).to_have_attribute("aria-pressed", "true")
        flashlight.click()
        expect(flashlight).to_have_attribute("aria-pressed", "false")
    with step(app, "add a second label photo to the same box"):
        see(app, "1 of up to 5 taken for this box.")
        take_photo(app, "Photograph another label")
        with app.page.expect_response("**/scan") as scanned:
            press(app, "Next")
        assert len(scanned.value.json()["labels"]) == 2
    with step(app, "pricing starts before the photo of the closed box"):
        see(app.page.main_frame, "Reading the label")
        see(app, "Photograph the closed box")
    with step(app, "a photo of the closed box finishes it, and says which number to write on it"):
        take_photo(app, "Photograph the closed box")
        see(app, "Good for the listing?")
        press(app, "Next")
        write_number(app, 1)
    with step(app, "the next box starts clean, also after leaving and coming back"):
        for _ in range(2):
            expect(app.get_by_role("heading", level=1)).to_have_text("Photograph the label")
            expect(app.get_by_text(re.compile("Marked with|Write this"))).to_have_count(0)
            reopen_scan(app)
    with step(app, "a lost connection keeps the box on the phone, and trying again sends it"):
        pick_box(app, "LEGO")
        app.page.route("**/api/items/**", lambda route: route.abort())
        take_label(app)
        see(app, "1 box not sent yet.", RESEARCH_MS)
        app.page.unroute("**/api/items/**")
        press(app, "Try again")
        expect(button(app, "Try again")).to_be_hidden()
        app.page.route("**/photos", lambda route: route.abort())
        take_photo(app, "Photograph the closed box")
        press(app, "Next")
        see(app, "1 photo not sent yet.", RESEARCH_MS)
        app.page.unroute("**/photos")
        press(app, "Try again")
        write_number(app, 2)
    with step(app, "scan a box whose pricing will fail, and one with an unreadable label"):
        scan(app, "Obscure", 3)
        scan(app, "Vintage", 4)
    with step(app, "a connection that drops for a moment recovers by itself"):
        pick_box(app, "Nintendo")
        for path in ("uploads", "items/scan"):
            app.page.route(f"**/api/{path}", lambda route: route.abort(), times=1)
        take_label(app)
        press(app, "Skip photo")
        see(app, "Write this number on the box")
        expect(button(app, "Try again")).to_have_count(0)
    with step(app, "skip the photo of the closed box"):
        write_number(app, 5)
    with step(app, "without flashlight control, the button opens the phone's own camera"):
        app.evaluate(NO_FLASHLIGHT)
        reopen_scan(app)
        flashlight.click()
        expect(button(app, "Next")).to_be_visible()
        expect(app.locator("video")).to_have_count(0)
    with step(app, "the phone's own camera stays on for the next label"):
        press(app, "Add another")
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
        scan(app, "KitchenAid", 6)
    with step(app, "the boxes scanned today are one tap away"):
        press(app, "6 boxes scanned today")
        see(app, re.compile("6 boxes scanned today, worth about"))
        app.page.keyboard.press("Escape")


def check_unnamed_box(app: Frame) -> None:
    with step(app, "Home says which box needs a name"):
        go(app, "Home")
        link(app, "Name box 4").click(timeout=RESEARCH_MS)
        see(app, re.compile("What.s in this box"))
        expect(app.get_by_role("img", name="The label")).to_be_visible()
        expect(button(app, "Find price")).to_be_disabled()
    with step(app, "new label photos start the box over, and it keeps its number"):
        link(app, "New label photos").click()
        see(app, "Box 4 keeps its number")
        retake_label(app, "Vintage")
        see(app, "Box 4 is being priced from the new label")
        expect(app.get_by_role("link", name="New label photos")).to_have_count(0)
        see(app, re.compile("What.s in this box"), RESEARCH_MS)
        see(app, "Box 4")
    with step(app, "naming the product starts the pricing"):
        app.get_by_label("Product name").fill("Vintage Radio")
        press(app, "Find price")
        see(app, "$28", RESEARCH_MS)
        see(app, re.compile("There were few sales to go by"))


def check_home(app: Frame) -> None:
    with step(app, "Home lists every box, newest first, with its shelf"):
        go(app, "Home")
        expect(rows(app)).to_have_count(6)
        see(row(app, "Obscure"), re.compile("Couldn.t price it"), RESEARCH_MS)
        see(row(app, "KitchenAid"), "$38.40", RESEARCH_MS)
        see(row(app, "Sony"), "Shelf A3")
        expect(rows(app).first).to_contain_text("KitchenAid")
        expect(rows(app).last).to_contain_text("Sony")
    with step(app, "sort by price, with unpriced boxes last"):
        for order, first in (("Highest price", "Sony"), ("Lowest price", "Vintage")):
            app.get_by_label("Sort by").select_option(order)
            expect(rows(app).first).to_contain_text(first)
            expect(rows(app).last).to_contain_text("Obscure")
    with step(app, "search by name or by the number on the box"):
        search = app.get_by_role("searchbox", name="Search boxes")
        for text, found in (("falcon", "LEGO"), ("3", "Obscure"), ("GE-1", "Sony")):
            search.fill(text)
            expect(rows(app).first).to_contain_text(found)
        search.fill("nothing like this")
        see(app, re.compile("Nothing matches"))
        press(app, "Clear the search")
        expect(rows(app)).to_have_count(6)
    with step(app, "a stage survives opening a box and going back"):
        show_stage(app, "Needs details")
        expect(rows(app).filter(has_text="LEGO")).to_have_count(0)
        count = rows(app).count()
        link(row(app, "Nintendo"), "Nintendo").click()
        see(app, f"of {count}")
        link(app, "Back").click()
        expect(rows(app)).to_have_count(count)
    with step(app, "what you type on a box is saved, even if you go back right away"):
        show_stage(app, "All")
        link(row(app, "Obscure"), "Obscure").click()
        app.get_by_label("Shelf", exact=True).fill("B7")
        app.evaluate("history.back()")
        see(row(app, "Obscure"), "Shelf B7")


def check_editing(app: Frame) -> None:
    price = app.get_by_label("Your own price")
    with step(app, "a discount changes the price"):
        open_box(app, "LEGO")
        see(app, "Used")
        link(app, "Edit").click()
        app.get_by_label("Discount").fill("30")
        press(app, "Save")
        see(app, "Box 2 saved")
        see(app, "$105")
    with step(app, "a price that isn't a number is explained"):
        link(app, "Edit").click()
        price.fill("abc")
        press(app, "Save")
        see(app, re.compile("own price as a number"))
    with step(app, "going back keeps what you typed, and Cancel throws it away"):
        app.evaluate("history.back()")
        link(app, "Edit").click()
        expect(price).to_have_value("abc")
        press(app, "Cancel")
        menu(app, app, "Edit")
        expect(price).to_have_value("")
        press(app, "Cancel")
    with step(app, "add a missing photo and category, then go straight to the next box"):
        app.goto(f"{URL}/boxes?q=Nintendo")
        see(row(app, "Nintendo"), "Needs a category and a photo", RESEARCH_MS)
        link(row(app, "Nintendo"), "Finish").click()
        expect(app.get_by_role("textbox", name="Category")).to_be_focused()
        pick_category(app)
        press(app, "Save, next box")
        see(app, re.compile("Edit box|What.s in this box|Know what it is"))
        go(app, "Home")
    with step(app, "when only the photo is missing, add it from the list"):
        photo = row(app, "Nintendo").locator("input[type=file]")
        photo.set_input_files(DEMO / "static/samples/nintendo.jpg")
        see(row(app, "Nintendo"), "Ready to export")
    with step(app, "a category that requires more fields asks for them"):
        open_box(app, "Nintendo")
        link(app, "Edit").click()
        app.get_by_role("textbox", name="Category").fill("11197")
        press(app, re.compile("Printer"))
        press(app, "Save")
        link(app, "Compatible Brand").click()
        expect(app.get_by_label("Compatible Brand")).to_be_focused()
        app.get_by_label("Compatible Brand").fill("for hp")
        press(app, "Save")
        see(app, "Box 5 is ready to export")
        see(app, "For HP")
    with step(app, "a box whose pricing failed is ready once you type a price and category"):
        open_box(app, "Obscure")
        see(app, re.compile("Claude is busy"))
        link(app, "Finish").click()
        price.fill("26.40")
        pick_category(app)
        press(app, "Save")
        see(app, "$26.40")
        see(app, "Box 3 is ready to export")
    with step(app, "the listings behind a price are shown"):
        open_box(app, "LEGO")
        see(app, re.compile("Sample reasoning"))
        app.get_by_text("Listings behind the price (3 counted, 1 not)").click()
        see(app, re.compile("Sample sales · Sold .* · For parts"))
    with step(app, "shipping is estimated from the weight, and typing another changes it"):
        estimate = app.get_by_text(re.compile(r"and about \$.* shipping$"))
        before = estimate.inner_text()
        link(app, "Edit").click()
        app.get_by_label("Packed weight (pounds)").fill("20")
        press(app, "Save")
        see(app, "You typed it")
        expect(estimate).not_to_have_text(before)
    with step(app, "a retry survives leaving, and its answer can be used and undone"):
        press(app, "Retry pricing")
        see(app, "Writing the listing")
        open_box(app, "LEGO")
        expect(button(app, "Use the retry")).to_be_visible(timeout=RESEARCH_MS)
        see(app, re.compile("^20 pounds"))
        press(app, "Use the retry")
        expect(app.get_by_text("You typed it")).to_have_count(0)
        press(app, "Undo")
        see(app, "You typed it")
    with step(app, "new label photos from Edit survive a lost connection and wait as a retry"):
        link(app, "Edit").click()
        link(app, "New label photos").click()
        app.page.route("**/labels", lambda route: route.abort())
        retake_label(app, "Sony")
        see(app, "Not sent yet")
        app.page.unroute("**/labels")
        press(app, "Try again")
        link(app, "See it").click()
        expect(button(app, "Use the retry")).to_be_visible(timeout=RESEARCH_MS)
        expect(app.get_by_role("heading", level=1)).to_contain_text("LEGO")
        see(app.locator("#retry"), re.compile("Sony"))
    with step(app, "Edit adds and deletes listing photos, and starts a retry"):
        link(app, "Edit").click()
        photos = app.get_by_role("list", name="Photos").locator("img")
        expect(photos).to_have_count(1)
        photo = app.get_by_role("list", name="Photos").locator("input[type=file]")
        photo.set_input_files(DEMO / "static/samples/lego.jpg")
        expect(photos).to_have_count(2)
        press(app, "Delete photo 2")
        press(app.get_by_role("dialog"), "Delete")
        expect(photos).to_have_count(1)
        press(app, "Retry again")
        link(app, "Pricing again…").click()
        expect(button(app, "Use the retry")).to_be_visible(timeout=RESEARCH_MS)


def check_selling(app: Frame) -> None:
    lego = row(app, "LEGO")
    with step(app, "every ready box has its own Export button, and Undo takes it back"):
        app.goto(f"{URL}/boxes")
        press(lego, "Export")
        question = app.get_by_role("dialog")
        question.get_by_label("Town and state").fill("Springfield, IL")
        with app.page.expect_download() as one:
            press(question, "Save and export")
        assert one.value.path().read_bytes().count(b"\r\nTestApp,GE-") == 1
        see(app, re.compile("Box 2 exported"))
        see(lego, re.compile("Goes live"))
        press(app, "Undo")
        see(lego, "Ready to export")
    with step(app, "each file's name says its batch and which box is in it"):
        with app.page.expect_download() as first:
            press(lego, "Export")
        see(lego, re.compile("Goes live"))
        with app.page.expect_download() as second:
            press_next(app, row(app, "Nintendo"), "Export")
        see(row(app, "Nintendo"), re.compile("Goes live"))
        files = [first.value.suggested_filename, second.value.suggested_filename]
        assert re.fullmatch(r"ebay-batch-2-.*-box-2\.csv", files[0]), files
        assert re.fullmatch(r"ebay-batch-3-.*-box-5\.csv", files[1]), files
    with step(app, "a file downloads again exactly as it was"):
        go(app, "Exports")
        see(app, "Get them on eBay")
        see(app, "Batch 3, 1 box")
        with app.page.expect_download() as again:
            press(app, "Download")
        assert again.value.path().read_bytes() == second.value.path().read_bytes()
    with step(app, "mark listed, sold and shipped with the button on the row"):
        go(app, "Home")
        for label, status in (
            ("Mark listed", "Goes live"),
            ("Mark sold", "Ship by"),
            ("Mark shipped", "Shipped"),
        ):
            press_next(app, lego, label)
            see(lego, re.compile(status))
        see(app, re.compile("Made"))
    with step(app, "undo a sale"):
        press_next(app, row(app, "Nintendo"), "Mark listed")
        press_next(app, row(app, "Nintendo"), "Mark sold")
        see(app, re.compile(r"Box 5 sold. \+\$"))
        press(app, "Undo")
        expect(button(row(app, "Nintendo"), "Mark sold")).to_be_visible()
    with step(app, "mark a box rejected by eBay, and find it under Next up"):
        menu(app, row(app, "Nintendo"), "eBay rejected it")
        link(app, "Fix box 5").click()
        see(app, "eBay rejected this box")
        expect(button(app, "Export again")).to_be_visible()
    with step(app, "archive a box, find it and bring it back"):
        press(app, "Dismiss")
        press(app, "Archive")
        link(app, "See archived").click()
        expect(row(app, "Nintendo")).to_be_visible()
        go(app, "Scan")
        expect(button(app, "5 boxes scanned today")).to_be_visible()
        go(app, "Home")
        show_stage(app, "Archived")
        press(row(app, "Nintendo"), "Unarchive")
        see(app, "No boxes at this stage.")
        show_stage(app, "All")
        expect(row(app, "Nintendo")).to_be_visible()
    with step(app, "deleting asks first"):
        menu(app, row(app, "Nintendo"), "Delete…")
        press(app.get_by_role("dialog"), "Cancel")
        menu(app, row(app, "Nintendo"), "Delete…")
        press(app.get_by_role("dialog"), "Delete")
        expect(rows(app)).to_have_count(5)


def check_full_garage(app: Frame) -> None:
    with step(app, "fill the garage with fake boxes"):
        press(app.page.main_frame, "Fill with fake boxes")
        see(app, re.compile("waiting in 30 boxes"))
        see(app, "Ship 4 boxes")
    with step(app, "a stage sorts by its own date"):
        for stage, order in (("Listed", "listed"), ("Sold", "due"), ("Shipped", "shipped")):
            show_stage(app, stage)
            expect(app.get_by_label("Sort by")).to_have_value(order)
    with step(app, "mark several boxes at once, and undo it"):
        show_stage(app, "Listed")
        press(app, "Select")
        for number in range(3):
            rows(app).locator("label").nth(number).click()
        press(app, "Mark sold (3)")
        see(app, re.compile(r"3 boxes sold. \+\$"))
        show_stage(app, "Sold")
        expect(rows(app)).to_have_count(7)
        press(app, "Undo")
        expect(rows(app)).to_have_count(4)
    with step(app, "what shipping cost comes off what you made"):
        go(app, "Money")
        made = app.get_by_text(re.compile(r"^\$[\d,.]+$")).first
        before = made.inner_text()
        cost = app.get_by_placeholder(re.compile("^About")).first
        cost.fill("10")
        cost.blur()
        expect(made).not_to_have_text(before)
    with step(app, "download the sales for taxes"):
        with app.page.expect_download() as sales:
            press(app, "Download for taxes")
        assert b"Sold for" in sales.value.path().read_bytes()


def check_settings(app: Frame) -> None:
    with step(app, "settings save by themselves"):
        go(app, "Settings")
        discount = app.get_by_label("Discount")
        discount.fill("15")
        discount.blur()
        see(app, "Saved")
    with step(app, "an impossible discount is explained"):
        discount.fill("999")
        discount.blur()
        see(app, re.compile("whole number from 0 to 90"))
    with step(app, "invite someone, change what they can do, and remove them"):
        app.get_by_label("Invite someone by email").fill("new@example.com")
        press(app, "Send invite")
        see(app, "Invite emailed to new@example.com")
        role = app.get_by_label("What new@example.com can do")
        role.select_option("Can change")
        expect(role).to_be_enabled()
        person = app.locator("#people li", has_text="new@example.com")
        menu(app, person, "Remove…")
        press(app.get_by_role("dialog"), "Remove")
        expect(person).to_have_count(0)
    with step(app, "the last owner can't leave"):
        app.get_by_label("What you@example.com can do").select_option("Can look")
        press(app.get_by_role("dialog"), "Stop")
        see(app, re.compile("needs at least one owner"))


def log_in_as(app: Frame, name: str) -> None:
    app.page.get_by_label("Log in as").select_option(f"{name}@example.com")
    see(app, re.compile("waiting in"))


def check_other_people(app: Frame) -> None:
    with step(app, "someone who can only look sees everything and changes nothing"):
        log_in_as(app, "dad")
        see(app, "You can look at everything, but not change it.")
        expect(app.get_by_role("link", name="Scan", exact=True)).to_have_count(0)
        expect(button(app, CHANGE_BUTTON)).to_have_count(0)
        expect(button(app, EXPORT_BUTTON)).to_have_count(0)
        row(app, "Shelf").get_by_role("link").first.click()
        see(app, "The listing")
        expect(link(app, "Edit")).to_have_count(0)
    with step(app, "someone with two garages sees their own first, and can switch"):
        log_in_as(app, "mia")
        expect(rows(app)).to_have_count(3)
        press(app, "Switch garage")
        press(app, "Your garage")
        expect(rows(app)).to_have_count(40)
    with step(app, "a box that couldn't be sent still goes to the garage it was scanned in"):
        log_in_as(app, "mia")
        app.page.route("**/api/items/scan", lambda route: route.abort())
        go(app, "Scan")
        press(app, "Type the name instead")
        app.get_by_label("Product name").fill("Vintage Radio")
        press(app.locator("[popover]:popover-open"), "Next")
        see(app, "1 box not sent yet.", RESEARCH_MS)
        go(app, "Home")
        press(app, "Switch garage")
        press(app, "Your garage")
        expect(rows(app)).to_have_count(40)
        see(app, "1 box not sent yet.", RESEARCH_MS)
        app.page.unroute("**/api/items/scan")
        press(app, "Try again")
        expect(button(app, "Try again")).to_be_hidden()
        expect(row(app, "Vintage Radio")).to_have_count(0)
        press(app, "Switch garage")
        press(app, "Mia's garage")
        expect(rows(app)).to_have_count(4)
        see(rows(app).first, "Vintage Radio")
        press(app, "Switch garage")
        press(app, "Your garage")
    with step(app, "someone who can change boxes still can't export them"):
        show_stage(app, "Ready")
        expect(rows(app)).to_have_count(5)
        expect(button(app, CHANGE_BUTTON)).to_be_visible()
        expect(button(app, EXPORT_BUTTON)).to_have_count(0)
    with step(app, "someone who was never invited gets in nowhere"):
        app.evaluate("document.cookie = 'email=stranger@example.com; path=/'")
        app.goto(f"{URL}/boxes")
        see(app, re.compile("Can.t open your garage"))
        log_in_as(app, "you")


def check_trouble(app: Frame) -> None:
    with step(app, "wrong addresses are explained"):
        app.goto(f"{URL}/box?id=nope")
        see(app, "Item not found")
        app.goto(f"{URL}/nope")
        see(app, "Page not found")
    with step(app, "a lost connection is explained, and trying again recovers"):
        app.page.route("**/api/**", lambda route: route.abort())
        app.goto(f"{URL}/boxes")
        see(app, re.compile("Can.t reach the app"))
        app.page.unroute("**/api/**")
        press(app, "Try again")
        see(app, re.compile("waiting in"))


def check_computer(app: Frame) -> None:
    page = app.page
    with step(app, "computer: a menu opens under its button"):
        opener = button(row(app, "Box 53"), "More for box 53")
        opener.click()
        button_box = opener.bounding_box()
        menu_box = app.locator("[popover]:popover-open").bounding_box()
        assert button_box and menu_box
        below = menu_box["y"] - button_box["y"] - button_box["height"]
        assert 0 <= below < 20, (button_box, menu_box)
        page.keyboard.press("Escape")
    with step(app, "computer: a question opens in the middle"):
        menu(app, row(app, "Box 53"), "Delete…")
        page.wait_for_timeout(400)
        question = app.get_by_role("dialog").bounding_box()
        assert question and abs(question["y"] + question["height"] / 2 - 450) < 20, question
        page.keyboard.press("Escape")
    with step(app, "computer: a search keeps the box you ticked, and the rest keep their buttons"):
        app.get_by_label("Select box 53").check()
        app.get_by_label("Search boxes").fill("keyboard")
        expect(button(rows(app).first, re.compile("^More for"))).to_be_visible()
        expect(app.get_by_role("toolbar")).to_have_count(0)
        press(app, "Clear the search")
        see(app.get_by_role("toolbar"), "1 selected")
        press(app, "Stop selecting")
    with step(app, "computer: / searches, and the arrow keys go from box to box"):
        page.keyboard.press("/")
        page.keyboard.type("toner")
        expect(rows(app).first).to_contain_text("Toner")
        first, second, *_ = names(app)
        row(app, first).get_by_role("link").first.click()
        expect(app.get_by_role("heading", level=1)).to_have_text(first)
        page.keyboard.press("ArrowRight")
        expect(app.get_by_role("heading", level=1)).to_have_text(second)
        page.keyboard.press("ArrowLeft")
        expect(app.get_by_role("heading", level=1)).to_have_text(first)
    with step(app, "computer: type a product name instead of a photo"):
        go(app, "Scan")
        press(app, "Type the name instead")
        expect(app.get_by_label("Product name")).to_be_focused()
        page.keyboard.type("Vintage Radio")
        press(app.locator("[popover]:popover-open"), "Next")
        press(app, "Skip photo")
        write_number(app, 59)
    with step(app, "computer: upload a label and a photo"):
        for name in ("sony-label", "sony"):
            with page.expect_file_chooser() as chooser:
                app.get_by_text("Upload a photo").click()
            chooser.value.set_files(DEMO / f"static/samples/{name}.jpg")
            press(app, "Next")
        write_number(app, 60)


def check_simulation(page: Page, app: Frame) -> None:
    with step(app, "the simulation shows every step up to the price"):
        press(page, "Simulate a box")
        for text in ("Reading the label", "Writing the listing", "Fetching sales", "bad matches"):
            see(page, re.compile(text), RESEARCH_MS)
        see(page, "Market price $205", RESEARCH_MS)
        see(app, "$174.25", RESEARCH_MS)


def check_homepage(page: Page) -> None:
    with step(page.main_frame, "the homepage demo plays by itself, from the photo to eBay"):
        for text in (
            "Your phone",
            "In the background",
            "Server hard drive",
            re.compile("not counted"),
            "$60",
            "Scheduled on eBay",
        ):
            see(page, text, RESEARCH_MS)
        expect(button(page, "Play again")).to_be_visible(timeout=RESEARCH_MS)
    with step(page.main_frame, "a visitor can jump to a step and pause there"):
        press(page, "Photo")
        press(page, "Pause")
        page.wait_for_timeout(6_000)
        see(page, "Photograph the label")
        press(page, "Play")
        see(page, "Write its number on the box")
    with step(page.main_frame, "the whole homepage demo fits on a phone's screen"):
        page.set_viewport_size({"width": 384, "height": 638})
        for name in ("Photo", "Write", "Shelf", "Next", "Price", "eBay"):
            press(page, name)
            demo = page.get_by_role("region", name="Demo").bounding_box()
            assert demo and demo["height"] <= 638, demo
        page.set_viewport_size({"width": 1280, "height": 900})
    with step(page.main_frame, "the homepage answers questions"):
        page.get_by_text("Am I charged for anything?").click()
        see(page, re.compile("invite only right now"))
    with step(page.main_frame, "the homepage refuses sign-ups"):
        press(page, "Sign up")
        see(page, re.compile("Not taking sign-ups"))


def open_page(browser: Browser, path: str) -> Page:
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(8_000)
    page.on("pageerror", lambda error: browser_errors.append(str(error)))
    page.goto(f"{URL}{path}")
    return page


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.firefox.launch()
        page = open_page(browser, "/phone")
        phone = page.frames[1]
        for check in (
            check_first_run,
            check_scanning,
            check_unnamed_box,
            check_home,
            check_editing,
            check_selling,
            check_full_garage,
            check_settings,
            check_other_people,
            check_trouble,
        ):
            check(phone)
        check_simulation(page, phone)
        check_computer(open_page(browser, "/boxes").main_frame)
        check_homepage(open_page(browser, "/"))
        browser.close()
    if browser_errors:
        sys.exit(f"Browser errors: {browser_errors}")
    print(f"\nAll {steps} steps passed.")


if __name__ == "__main__":
    main()
