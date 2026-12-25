import csv
import gzip
import re
from collections.abc import Iterable
from functools import lru_cache
from operator import itemgetter
from pathlib import Path

from garage_ebay.schemas import Category

DATA_FILE = Path(__file__).parents[1] / "data/categories.csv.gz"


def words(text: str) -> set[str]:
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]+", text.lower())}


@lru_cache
def load_categories() -> dict[str, Category]:
    with gzip.open(DATA_FILE, "rt", encoding="utf-8", newline="") as file:
        return {row[0]: Category(id=row[0], path=row[1]) for row in csv.reader(file)}


@lru_cache
def category_words() -> list[tuple[Category, set[str], set[str]]]:
    return [
        (category, words(category.path), words(category.path.rpartition(" > ")[2]))
        for category in load_categories().values()
    ]


def find_categories(ids: Iterable[str]) -> list[Category]:
    categories = load_categories()
    return [categories[i] for i in ids if i in categories]


def search_categories(query: str, limit: int = 20) -> list[Category]:
    wanted = words(query)
    matches = [
        ((-len(wanted & path), -len(wanted & name), len(path), category.path), category)
        for category, path, name in category_words()
        if wanted & path
    ]
    return [category for _, category in sorted(matches, key=itemgetter(0))[:limit]]
