from typing import Annotated

from fastapi import APIRouter, Query

from garage_ebay.schemas import Category
from garage_ebay.services.categories import search_categories

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[Category])
def search(q: Annotated[str, Query(min_length=1, max_length=100)]) -> list[Category]:
    return search_categories(q)
