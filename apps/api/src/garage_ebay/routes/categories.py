from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from garage_ebay.routes.deps import SessionDep
from garage_ebay.services.categories import Category, load_categories, search_categories
from garage_ebay.services.specifics import CategoryRules, find_rules

router = APIRouter(prefix="/categories", tags=["categories"])


class CategoryDetails(CategoryRules):
    path: str


@router.get("")
def search(q: Annotated[str, Query(min_length=1, max_length=100)]) -> list[Category]:
    return search_categories(q)


@router.get("/{category_id}")
def get_category(category_id: str, session: SessionDep) -> CategoryDetails:
    category = load_categories().get(category_id)
    if category is None:
        raise HTTPException(404, "eBay has no category with this ID.")
    rules = find_rules(session, category_id)
    return CategoryDetails(path=category.path, **rules.model_dump())
