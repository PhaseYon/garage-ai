import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.models import ACTIVE_STATUSES, Item, ItemStatus, Photo

UPC = "012345678905"
OTHER_UPC = "036000291452"


def count_items(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Item)) or 0


def scan(client: TestClient, upc: str, *, confirm: bool = False) -> dict[str, object]:
    response = client.post("/items/scan", json={"upc": upc, "confirm_duplicate": confirm})
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


def test_scan_saves_the_box(client: TestClient) -> None:
    item = scan(client, f"  {UPC}\n")

    assert (item["upc"], item["status"], item["research_state"]) == (UPC, "scanned", "waiting")
    assert client.get(f"/items/{item['id']}").json() == item


@pytest.mark.parametrize("upc", ["012345678904", "1234", "01234567890A", ""])
def test_scan_rejects_invalid_barcode_and_saves_nothing(
    client: TestClient, session: Session, upc: str
) -> None:
    assert client.post("/items/scan", json={"upc": upc}).status_code == 422
    assert count_items(session) == 0


def test_rescan_warns_until_confirmed(client: TestClient, session: Session) -> None:
    first = scan(client, UPC)

    for same in (UPC, "0" + UPC):
        response = client.post("/items/scan", json={"upc": same})
        assert response.status_code == 409
        assert [i["id"] for i in response.json()["existing_items"]] == [first["id"]]
    assert count_items(session) == 1

    scan(client, UPC, confirm=True)
    assert count_items(session) == 2


@pytest.mark.parametrize("status", ItemStatus)
def test_only_active_items_count_as_duplicates(
    client: TestClient, session: Session, status: ItemStatus
) -> None:
    session.add(Item(upc=UPC, status=status))
    session.commit()

    response = client.post("/items/scan", json={"upc": UPC})

    assert response.status_code == (409 if status in ACTIVE_STATUSES else 201)


def test_get_unknown_item_is_404(client: TestClient) -> None:
    assert client.get(f"/items/{uuid.uuid4()}").status_code == 404


def test_list_items_newest_first(client: TestClient) -> None:
    first = scan(client, UPC)
    second = scan(client, OTHER_UPC)

    assert [i["id"] for i in client.get("/items").json()] == [second["id"], first["id"]]


def ready_item(session: Session, **fields: object) -> Item:
    values = {"title": "Sony headphones", "category_id": "112529", "market_price": 62, **fields}
    item = Item(upc=UPC, status=ItemStatus.AWAITING_APPROVAL, photos=[Photo()], **values)
    session.add(item)
    session.commit()
    return item


def test_price_follows_default_then_item_discount(client: TestClient, session: Session) -> None:
    url = f"/items/{ready_item(session).id}"

    assert client.get(url).json()["price"] == "49.60"
    assert client.get(url).json()["payout"] == "42.05"

    client.put("/preferences", json={"discount_percent": 30})
    assert client.get(url).json()["price"] == "43.40"

    assert client.patch(url, json={"discount_percent": 50}).json()["price"] == "31.00"
    assert client.patch(url, json={"final_price": "20.00"}).json()["price"] == "20.00"
    assert client.patch(url, json={"discount_percent": None}).json()["price"] == "43.40"


def test_approval_freezes_price_and_editing_undoes_it(client: TestClient, session: Session) -> None:
    item = ready_item(session)

    approved = client.post("/items/approve", json={"ids": [str(item.id)]}).json()[0]
    client.put("/preferences", json={"discount_percent": 90})

    assert approved["status"] == "approved"
    assert client.get(f"/items/{item.id}").json()["price"] == "49.60"
    edited = client.patch(f"/items/{item.id}", json={"title": "New title"}).json()
    assert edited["status"] == "awaiting_approval"


def test_approval_is_all_or_nothing(client: TestClient, session: Session) -> None:
    good, bad = ready_item(session), ready_item(session, category_id=None)

    response = client.post("/items/approve", json={"ids": [str(good.id), str(bad.id)]})
    session.rollback()

    assert response.status_code == 409
    assert client.get(f"/items/{good.id}").json()["status"] == "awaiting_approval"


@pytest.mark.parametrize(
    ("start", "target", "code"),
    [
        ("exported", "listed", 200),
        ("listed", "sold", 200),
        ("sold", "shipped", 200),
        ("scanned", "archived", 200),
        ("scanned", "sold", 409),
        ("listed", "archived", 409),
        ("scanned", "approved", 422),
    ],
)
def test_status_moves(
    client: TestClient, session: Session, start: str, target: str, code: int
) -> None:
    item = ready_item(session)
    item.status = ItemStatus(start)
    session.commit()

    response = client.post(f"/items/{item.id}/status", json={"status": target})

    assert response.status_code == code


def test_exported_item_cannot_be_edited(client: TestClient, session: Session) -> None:
    item = ready_item(session)
    item.status = ItemStatus.EXPORTED
    session.commit()

    assert client.patch(f"/items/{item.id}", json={"title": "x"}).status_code == 409
