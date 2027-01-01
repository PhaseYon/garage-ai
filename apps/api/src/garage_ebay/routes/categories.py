from typing import Annotated

from fastapi import APIRouter, Query

from garage_ebay.routes.deps import SessionDep
from garage_ebay.services.categories import Category, search_categories
from garage_ebay.services.specifics import CategoryRules, find_rules

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
def search(q: Annotated[str, Query(min_length=1, max_length=100)]) -> list[Category]:
    return search_categories(q)


@router.get("/{category_id}/fields")
def list_fields(category_id: str, session: SessionDep) -> CategoryRules:
    return find_rules(session, category_id)
