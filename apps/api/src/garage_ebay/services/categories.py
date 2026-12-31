import csv
import gzip
import re
from functools import lru_cache
from operator import itemgetter
from pathlib import Path

from pydantic import BaseModel

DATA_FILE = Path(__file__).parents[1] / "data/categories.csv.gz"


class Category(BaseModel):
    id: str
    path: str


def words(text: str) -> set[str]:
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]+", text.lower())}


@lru_cache
def load_categories() -> dict[str, Category]:
    with gzip.open(DATA_FILE, "rt", encoding="utf-8", newline="") as file:
        return {row[0]: Category(id=row[0], path=row[1]) for row in csv.reader(file)}


def list_categories(top: str) -> str:
    groups: dict[str, list[str]] = {}
    for category in load_categories().values():
        if category.path.startswith(f"{top} > "):
            parent, _, name = category.path.rpartition(" > ")
            groups.setdefault(parent.removeprefix(f"{top} > "), []).append(name)
    return "\n".join(f"{parent}: {' | '.join(names)}" for parent, names in groups.items())


@lru_cache
def category_words() -> list[tuple[Category, set[str], set[str]]]:
    return [
        (category, words(category.path), words(category.path.rpartition(" > ")[2]))
        for category in load_categories().values()
    ]


def search_categories(query: str, limit: int = 20) -> list[Category]:
    by_id = load_categories().get(query.strip())
    if by_id:
        return [by_id]
    wanted = words(query)
    matches = [
        ((-len(wanted & path), -len(wanted & name) / len(name), len(path), category.path), category)
        for category, path, name in category_words()
        if wanted & path
    ]
    return [category for _, category in sorted(matches, key=itemgetter(0))[:limit]]


def match_category(path: str) -> Category | None:
    wanted, wanted_name = words(path), words(path.rpartition(" > ")[2])
    fits = [row for row in category_words() if wanted <= row[1] and wanted_name <= row[2]]
    exact = [row for row in fits if row[1:] == (wanted, wanted_name)]
    best = exact or fits
    return best[0][0] if len(best) == 1 else None
