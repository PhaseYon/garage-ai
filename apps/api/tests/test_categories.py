from fastapi.testclient import TestClient

from garage_ebay.services.categories import find_categories

HEADPHONES = {
    "id": "112529",
    "path": "Consumer Electronics > Portable Audio & Headphones > Headphones",
}


def test_search_puts_the_best_match_first(client: TestClient) -> None:
    results = client.get("/categories", params={"q": "Sony wireless headphone"}).json()

    assert results[0] == HEADPHONES
    assert len(results) == 20
    assert client.get("/categories", params={"q": "zzzz"}).json() == []


def test_find_categories_drops_unknown_and_parent_ids() -> None:
    assert [c.id for c in find_categories(["112529", "293", "999999999"])] == ["112529"]
