from fastapi import APIRouter

from garage_ebay.routes.access import GarageDep
from garage_ebay.routes.deps import SessionDep
from garage_ebay.routes.find import ItemDep, read_item
from garage_ebay.schemas import ItemRead, ResearchRequest
from garage_ebay.services.limits import SCANS
from garage_ebay.services.queue import name_product

router = APIRouter(tags=["research"])


@router.post("/items/{item_id}/research", status_code=202)
def research(
    item: ItemDep, body: ResearchRequest, garage: GarageDep, session: SessionDep
) -> ItemRead:
    SCANS.spend(session, garage.id)
    name_product(session, item, body.product_name)
    return read_item(item)
