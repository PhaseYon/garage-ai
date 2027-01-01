from fastapi import APIRouter

from garage_ebay.routes.access import GarageDep
from garage_ebay.routes.deps import SessionDep
from garage_ebay.routes.find import ItemDep, read_item
from garage_ebay.schemas import ItemRead, NewLabels, ResearchRequest
from garage_ebay.services.limits import SCANS
from garage_ebay.services.queue import name_product
from garage_ebay.services.retries import replace_labels, start_retry, swap_results

router = APIRouter(tags=["research"])


@router.post("/items/{item_id}/research", status_code=202)
def research(
    item: ItemDep, body: ResearchRequest, garage: GarageDep, session: SessionDep
) -> ItemRead:
    SCANS.spend(session, garage.id)
    name_product(session, item, body.product_name)
    return read_item(item)


@router.post("/items/{item_id}/retry", status_code=202)
def retry(item: ItemDep, garage: GarageDep, session: SessionDep) -> ItemRead:
    SCANS.spend(session, garage.id)
    start_retry(session, item)
    return read_item(item)


@router.put("/items/{item_id}/labels", status_code=202)
def new_labels(item: ItemDep, body: NewLabels, garage: GarageDep, session: SessionDep) -> ItemRead:
    SCANS.spend(session, garage.id)
    replace_labels(session, item, body.labels)
    return read_item(item)


@router.post("/items/{item_id}/retry/use")
def use_retry(item: ItemDep, session: SessionDep) -> ItemRead:
    swap_results(session, item)
    return read_item(item)
