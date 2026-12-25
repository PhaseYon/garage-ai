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


def test_scan_saves_item_as_scanned(client: TestClient, session: Session) -> None:
    item = scan(client, UPC)

    assert item["upc"] == UPC
    assert item["status"] == "scanned"
    assert item["research_state"] == "pending"
    assert count_items(session) == 1


def test_scan_trims_spaces_around_barcode(client: TestClient) -> None:
    assert scan(client, f"  {UPC}\n")["upc"] == UPC


@pytest.mark.parametrize("upc", ["012345678904", "1234", "01234567890A", ""])
def test_scan_rejects_invalid_barcode_and_saves_nothing(
    client: TestClient, session: Session, upc: str
) -> None:
    response = client.post("/items/scan", json={"upc": upc})

    assert response.status_code == 422
    assert count_items(session) == 0


def test_rescan_of_active_barcode_warns_and_saves_nothing(
    client: TestClient, session: Session
) -> None:
    first = scan(client, UPC)

    response = client.post("/items/scan", json={"upc": UPC})

    assert response.status_code == 409
    body = response.json()
    assert [i["id"] for i in body["existing_items"]] == [first["id"]]
    assert count_items(session) == 1


def test_confirmed_rescan_saves_second_item(client: TestClient, session: Session) -> None:
    scan(client, UPC)

    second = scan(client, UPC, confirm=True)

    assert second["upc"] == UPC
    assert count_items(session) == 2


def test_upc_a_and_ean_13_forms_count_as_duplicates(client: TestClient) -> None:
    scan(client, UPC)

    response = client.post("/items/scan", json={"upc": "0" + UPC})

    assert response.status_code == 409


def test_different_barcode_is_not_a_duplicate(client: TestClient) -> None:
    scan(client, UPC)
    scan(client, OTHER_UPC)


@pytest.mark.parametrize("status", sorted(set(ItemStatus) - ACTIVE_STATUSES))
def test_inactive_item_does_not_trigger_warning(
    client: TestClient, session: Session, status: ItemStatus
) -> None:
    session.add(Item(upc=UPC, status=status))
    session.commit()

    scan(client, UPC)


@pytest.mark.parametrize("status", sorted(ACTIVE_STATUSES))
def test_every_active_status_triggers_warning(
    client: TestClient, session: Session, status: ItemStatus
) -> None:
    session.add(Item(upc=UPC, status=status))
    session.commit()

    assert client.post("/items/scan", json={"upc": UPC}).status_code == 409


def test_get_item_by_id(client: TestClient) -> None:
    item = scan(client, UPC)

    response = client.get(f"/items/{item['id']}")

    assert response.status_code == 200
    assert response.json() == item


def test_get_unknown_item_is_404(client: TestClient) -> None:
    assert client.get(f"/items/{uuid.uuid4()}").status_code == 404


def test_get_item_with_malformed_id_is_422(client: TestClient) -> None:
    assert client.get("/items/not-a-uuid").status_code == 422


def test_list_items_newest_first(client: TestClient) -> None:
    first = scan(client, UPC)
    second = scan(client, OTHER_UPC)

    response = client.get("/items")

    assert response.status_code == 200
    assert [i["id"] for i in response.json()] == [second["id"], first["id"]]


def test_list_items_paginates(client: TestClient) -> None:
    scan(client, UPC)
    newest = scan(client, OTHER_UPC)

    page = client.get("/items", params={"limit": 1}).json()

    assert [i["id"] for i in page] == [newest["id"]]
    assert len(client.get("/items", params={"limit": 1, "offset": 1}).json()) == 1


def test_list_items_rejects_out_of_range_limit(client: TestClient) -> None:
    assert client.get("/items", params={"limit": 0}).status_code == 422
    assert client.get("/items", params={"limit": 501}).status_code == 422


def ready_item(session: Session, **fields: object) -> Item:
    values = {"title": "Sony headphones", "category_id": "112529", "market_price": 62, **fields}
    item = Item(upc=UPC, status=ItemStatus.AWAITING_APPROVAL, photos=[Photo()], **values)
    session.add(item)
    session.commit()
    return item


def test_price_follows_default_then_item_discount(client: TestClient, session: Session) -> None:
    url = f"/items/{ready_item(session).id}"

    assert client.get(url).json()["price"] == "49.60"
    assert client.get(url).json()["payout"] == "34.05"

    client.put("/preferences", json={"discount_percent": 30, "label_cost": "8.00"})
    assert client.get(url).json()["price"] == "43.40"

    assert client.patch(url, json={"discount_percent": 50}).json()["price"] == "31.00"
    assert client.patch(url, json={"final_price": "20.00"}).json()["price"] == "20.00"
    assert client.patch(url, json={"discount_percent": None}).json()["price"] == "43.40"


def test_approval_freezes_price_and_editing_undoes_it(client: TestClient, session: Session) -> None:
    item = ready_item(session)

    approved = client.post("/items/approve", json={"ids": [str(item.id)]}).json()[0]
    client.put("/preferences", json={"discount_percent": 90, "label_cost": "8.00"})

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
