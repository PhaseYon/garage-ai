import pytest
from fastapi.testclient import TestClient

from garage_ebay.services.categories import match_category, search_categories

HEADPHONES = {
    "id": "112529",
    "path": "Consumer Electronics > Portable Audio & Headphones > Headphones",
}


def test_search_puts_the_best_match_first(client: TestClient) -> None:
    results = client.get("/categories", params={"q": "Sony wireless headphone"}).json()

    assert results[0] == HEADPHONES
    assert len(results) == 20
    assert client.get("/categories", params={"q": "zzzz"}).json() == []


def test_search_accepts_an_id_or_full_path() -> None:
    assert [c.id for c in search_categories("112529")] == ["112529"]
    assert search_categories(HEADPHONES["path"])[0].id == "112529"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (HEADPHONES["path"], "112529"),
        ("Video Games & Consoles > Video Games", "139973"),
        ("Toys & Hobbies > Building Toys > LEGO Complete Sets & Packs", "19006"),
        ("Home & Garden > Tools & Workshop Equipment > Power Tools > Drills", None),
        ("Made Up > Category", None),
        ("", None),
    ],
)
def test_match_category_only_accepts_a_single_clear_match(path: str, expected: str | None) -> None:
    category = match_category(path)
    assert (category.id if category else None) == expected
