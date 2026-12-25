import csv
import hashlib
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from garage_ebay.models import Condition, Export, Item, ItemStatus
from garage_ebay.services.exports import HEADER, build_csv, one_line, safe_html, upc_a

EBAY_HEADER_SHA256 = "90a49da84a18c417ae4611430090267de890c566648fe9cfd3030fa255dec4b1"


def add_item(session: Session, status: ItemStatus = ItemStatus.APPROVED, **fields: object) -> Item:
    values = {"title": "Lamp", "category_id": "112529", "final_price": Decimal("49.60"), **fields}
    item = Item(upc="012345678905", status=status, **values)
    session.add(item)
    session.commit()
    return item


def test_row_survives_tricky_text(session: Session) -> None:
    item = add_item(
        session,
        title='=Lamp, 12" "retro"\n🎧',
        description='<p class="x">Big,\r\n"bright" & new</p><script>alert(1)</script>',
    )

    content = build_csv([item])
    columns, row = list(csv.reader(content.splitlines()))[-2:]

    assert hashlib.sha256(HEADER.encode()).hexdigest() == EBAY_HEADER_SHA256
    assert content.startswith(HEADER)
    assert content.count("\n") == content.count("\r\n") == 6
    assert dict(zip(columns[1:], row[1:], strict=True)) == {
        "Custom label (SKU)": item.sku,
        "Category ID": "112529",
        "Title": 'Lamp, 12" "retro" 🎧',
        "UPC": "012345678905",
        "Price": "49.60",
        "Quantity": "1",
        "Item photo URL": "",
        "Condition ID": "NEW",
        "Description": '<p>Big, "bright" &amp; new</p>&lt;script&gt;alert(1)&lt;/script&gt;',
        "Format": "FixedPrice",
    }
    assert row[0] == "Draft"


@pytest.mark.parametrize(
    ("raw", "safe"),
    [
        ("a<br/>b<BR />", "a<br>b<BR>"),
        ("<b onclick='x'>hi</b>", "<b>hi</b>"),
        ("<body><img src=x>", "&lt;body&gt;&lt;img src=x&gt;"),
        ("&lt;script&gt; &amp; 3 < 4", "&lt;script&gt; &amp; 3 &lt; 4"),
        ("<b <script>", "&lt;b &lt;script&gt;"),
    ],
)
def test_description_keeps_only_safe_tags(raw: str, safe: str) -> None:
    assert safe_html(raw) == safe


def test_titles_with_a_leading_sign_are_kept() -> None:
    assert one_line("-20 Degree Sleeping Bag") == "-20 Degree Sleeping Bag"


def test_upc_column_only_gets_twelve_digit_codes() -> None:
    assert upc_a("0012345678905") == "012345678905"
    assert upc_a("4006381333931") == ""


@pytest.mark.parametrize(
    ("condition", "expected"),
    [("new", "NEW"), ("used", "USED"), ("open_box", ""), ("for_parts", "")],
)
def test_condition_column(session: Session, condition: str, expected: str) -> None:
    content = build_csv([add_item(session, condition=Condition(condition))])

    assert list(csv.reader(content.splitlines()))[-1][8] == expected


def test_export_takes_only_approved_items_once(client: TestClient, session: Session) -> None:
    approved = add_item(session)
    waiting = add_item(session, ItemStatus.AWAITING_APPROVAL)

    response = client.post("/exports")

    assert response.status_code == 201
    export = response.json()
    assert export["item_count"] == 1
    assert approved.status == ItemStatus.EXPORTED
    assert str(approved.export_id) == export["id"]
    assert waiting.status == ItemStatus.AWAITING_APPROVAL
    assert client.post("/exports").status_code == 409
    assert client.get("/exports").json() == [export]


def test_download_returns_the_stored_file(client: TestClient, session: Session) -> None:
    add_item(session, title="Lámpara 🎧")
    export_id = client.post("/exports").json()["id"]
    export = session.get_one(Export, export_id)

    response = client.get(f"/exports/{export_id}/file")

    assert response.content == export.content.encode()
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    day = export.created_at.astimezone().date()
    assert response.headers["content-disposition"] == (
        f'attachment; filename="ebay-drafts-{day}-1-items.csv"'
    )


def test_download_of_unknown_export_is_404(client: TestClient) -> None:
    assert client.get("/exports/00000000-0000-0000-0000-000000000000/file").status_code == 404
