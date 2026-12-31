from fastapi import APIRouter

from garage_ebay.routes.deps import ItemDep, SessionDep, read_item
from garage_ebay.schemas import ItemRead, ResearchRequest
from garage_ebay.services.research import name_product

router = APIRouter(tags=["research"])


@router.post("/items/{item_id}/research", status_code=202)
def research(item: ItemDep, body: ResearchRequest, session: SessionDep) -> ItemRead:
    name_product(session, item, body.product_name)
    return read_item(session, item)
