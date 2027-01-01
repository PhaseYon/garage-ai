import csv
import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from garage_ebay.models import Condition, Export, Garage, Item, ItemStatus, Photo
from garage_ebay.services.exports import (
    DRAFT_HEADER,
    LIVE_HEADER,
    as_html,
    build_drafts,
    build_listings,
    one_line,
)
from tests.conftest import BUCKET, export, jpeg, ready_item, upload

AddItem = Callable[..., Item]

DRAFT_SHA256 = "90a49da84a18c417ae4611430090267de890c566648fe9cfd3030fa255dec4b1"
LIVE_SHA256 = "7bf2f22ce2f58f3ce30180cd553326c2387f7a75ac95d62a886bf1522078aeec"
START = datetime(2027, 1, 13, 18, tzinfo=UTC)


@pytest.fixture
def add(session: Session, garage: Garage) -> AddItem:
    def add_lamp(status: ItemStatus = ItemStatus.READY, **fields: object) -> Item:
        price = Decimal("49.60")
        values = {"title": "Lamp", "final_price": price, "exported_price": price, **fields}
        return ready_item(session, garage, status=status, **values)

    return add_lamp


def test_row_survives_tricky_text(add: AddItem) -> None:
    item = add(
        title='=Lamp, 12" "retro"\n🎧',
        description='Big,\r\n"bright" & new\r\n\r\n<script>alert(1)</script>',
    )

    content = build_drafts([item])
    columns, row = list(csv.reader(content.splitlines()))[-2:]

    assert hashlib.sha256(DRAFT_HEADER.encode()).hexdigest() == DRAFT_SHA256
    assert content.startswith(DRAFT_HEADER)
    assert content.count("\n") == content.count("\r\n") == 6
    assert dict(zip(columns[1:], row[1:], strict=True)) == {
        "Custom label (SKU)": item.sku,
        "Category ID": "112529",
        "Title": 'Lamp, 12" "retro" 🎧',
        "UPC": "",
        "Price": "49.60",
        "Quantity": "1",
        "Item photo URL": "",
        "Condition ID": "NEW",
        "Description": '<p>Big, "bright" &amp; new</p><p>&lt;script&gt;alert(1)&lt;/script&gt;</p>',
        "Format": "FixedPrice",
    }
    assert row[0] == "Draft"


def test_description_becomes_escaped_paragraphs() -> None:
    assert (
        as_html("One\nline\n\n\n<b>2 & 3</b>\n")
        == "<p>One line</p><p>&lt;b&gt;2 &amp; 3&lt;/b&gt;</p>"
    )
    assert as_html("") == ""


def test_titles_with_a_leading_sign_are_kept() -> None:
    assert one_line("-20 Degree Sleeping Bag") == "-20 Degree Sleeping Bag"


@pytest.mark.parametrize(
    ("condition", "expected"),
    [("new", "NEW"), ("used", "USED"), ("open_box", ""), ("for_parts", "")],
)
def test_condition_column(add: AddItem, condition: str, expected: str) -> None:
    content = build_drafts([add(condition=Condition(condition))])

    assert list(csv.reader(content.splitlines()))[-1][8] == expected


def test_export_takes_only_ready_boxes_and_only_once(client: TestClient, add: AddItem) -> None:
    ready, other = add(), add()
    waiting, archived = add(ItemStatus.SCANNED), add(archived_at=START)

    assert export(client, ready, waiting).status_code == 409
    assert export(client, ready, archived).status_code == 409
    made = export(client, ready)

    assert made.status_code == 201
    assert made.json()["item_count"] == 1
    assert str(ready.export_id) == made.json()["id"]
    assert (ready.status, other.status) == (ItemStatus.EXPORTED, ItemStatus.READY)
    assert export(client, ready).status_code == 409
    assert client.get("/exports").json() == [made.json()]


def test_a_rejected_box_goes_straight_into_a_new_file(client: TestClient, add: AddItem) -> None:
    rejected, unfinished = add(ItemStatus.FAILED), add(ItemStatus.ENDED, title=None)

    assert export(client, rejected).status_code == 201
    assert rejected.status == ItemStatus.EXPORTED
    assert (
        export(client, unfinished).json()["detail"]
        == f"Box {unfinished.number} still needs: title."
    )


def test_an_export_can_be_undone_until_a_box_moves_on(client: TestClient, add: AddItem) -> None:
    items = [add(final_price=None, exported_price=None, market_price=62) for _ in range(2)]
    first = export(client, *items).json()["id"]

    assert client.delete(f"/exports/{first}").status_code == 204
    assert client.get("/exports").json() == []
    client.patch("/garage", json={"discount_percent": 50})
    assert client.get(f"/items/{items[0].id}").json()["price"] == "31.00"

    again = export(client, *items).json()
    second = again["id"]
    assert again["batch"] == 2
    client.post("/items/status", json={"ids": [str(items[1].id)], "status": "listed"})
    assert client.delete(f"/exports/{second}").status_code == 409


def test_exporting_locks_the_price(client: TestClient, session: Session, add: AddItem) -> None:
    item = add(final_price=None, exported_price=None, market_price=62)

    export(client, item)
    client.patch("/garage", json={"discount_percent": 90})

    assert client.get(f"/items/{item.id}").json()["price"] == "49.60"
    assert ",49.60," in session.scalars(select(Export.content)).one()


def test_download_returns_the_stored_file(
    client: TestClient, session: Session, add: AddItem
) -> None:
    export_id = export(client, add(title="Lámpara 🎧")).json()["id"]

    response = client.get(f"/exports/{export_id}/file")

    assert response.content == session.get_one(Export, export_id).content.encode()
    assert response.headers["content-type"] == "text/csv; charset=utf-8"


def test_download_of_unknown_export_is_404(client: TestClient) -> None:
    assert client.get("/exports/00000000-0000-0000-0000-000000000000/file").status_code == 404


def last_row(content: str) -> dict[str, str]:
    columns, row = list(csv.reader(content.splitlines()))[-2:]
    return {name: value for name, value in zip(columns, row, strict=True) if value}


@pytest.mark.usefixtures("aws")
def test_a_bucket_makes_scheduled_listings_with_photo_links(
    client: TestClient, session: Session, garage: Garage, add: AddItem
) -> None:
    item = add(brand="HP", item_type="DDR4 SDRAM")
    for _ in range(2):
        client.post(f"/items/{item.id}/photos", json={"upload_id": upload(client, jpeg())})
    garage.ships_from = ""
    assert "town" in export(client, item).json()["detail"]
    client.patch("/garage", json={"ships_from": "Springfield, IL"})

    made = session.get_one(Export, export(client, item).json()["id"])
    row = last_row(made.content)

    assert row["PicURL"].split("|") == [
        f"https://{BUCKET}.s3.us-east-2.amazonaws.com/photos/{photo.id}.jpg"
        for photo in item.photos
    ]
    assert made.starts_at
    assert timedelta(hours=23) < made.starts_at - datetime.now(UTC) <= timedelta(hours=24)
    assert row["ScheduleTime"] == f"{made.starts_at.astimezone(UTC):%Y-%m-%d %H:%M:%S}"
    download = client.get(f"/exports/{made.id}/file")
    assert download.content.startswith(b"\xef\xbb\xbfInfo,Version=1.0.0")

    client.post("/items/status", json={"ids": [str(item.id)], "status": "listed"})
    assert item.listed_at == made.starts_at


def test_a_live_row_has_everything_ebay_requires(add: AddItem) -> None:
    item = add(brand="HP", item_type="DDR4 SDRAM", photos=[Photo()])

    content = build_listings([item], START)
    row = last_row(content)

    assert hashlib.sha256(LIVE_HEADER.encode()).hexdigest() == LIVE_SHA256
    assert content.startswith(LIVE_HEADER)
    required = {name for name in next(csv.reader([LIVE_HEADER.splitlines()[-1]])) if name[0] == "*"}
    assert required <= row.keys()
    action, *_ = row
    assert row.pop(action) == "Add"
    assert row.pop("PicURL").endswith(".jpg")
    assert row == {
        "CustomLabel": item.sku,
        "*Category": "112529",
        "*Title": "Lamp",
        "ScheduleTime": "2027-01-13 18:00:00",
        "*ConditionID": "1000",
        "*C:Brand": "HP",
        "*C:Type": "DDR4 SDRAM",
        "*Description": "<p>Lamp</p>",
        "*Format": "FixedPrice",
        "*Duration": "GTC",
        "*StartPrice": "49.60",
        "*Quantity": "1",
        "*Location": "Springfield, IL",
        "ShippingType": "Flat",
        "ShippingService-1:Option": "USPSPriority",
        "ShippingService-1:Cost": "0.00",
        "*DispatchTimeMax": "3",
        "*ReturnsAcceptedOption": "ReturnsAccepted",
        "ReturnsWithinOption": "Days_30",
        "RefundOption": "MoneyBack",
        "ShippingCostPaidByOption": "Buyer",
    }


def test_ebay_fields_get_their_own_columns(add: AddItem) -> None:
    kit = add(specifics={"Compatible Brand": "For HP", "Compatible Series": "HP Envy"})
    lamp = add()

    rows = list(csv.reader(build_listings([kit, lamp], START).splitlines()))
    columns = rows[-3]
    filled, empty = (dict(zip(columns, row, strict=True)) for row in rows[-2:])

    assert len(columns) == len(set(columns))
    assert filled["C:Compatible Brand"] == "For HP"
    assert filled["C:Compatible Series"] == "HP Envy"
    assert (empty["C:Compatible Brand"], empty["C:Compatible Series"]) == ("", "")
