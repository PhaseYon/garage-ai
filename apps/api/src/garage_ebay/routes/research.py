from fastapi import APIRouter

from garage_ebay.routes.deps import ItemDep, SessionDep, read_item
from garage_ebay.schemas import ItemRead, ResearchRequest
from garage_ebay.services.research import begin_research

router = APIRouter(tags=["research"])


@router.post("/items/{item_id}/research", status_code=202)
def research(item: ItemDep, body: ResearchRequest, session: SessionDep) -> ItemRead:
    begin_research(session, item, body.hint, body.product_name)
    return read_item(session, item)
