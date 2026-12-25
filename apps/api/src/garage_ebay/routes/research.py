from fastapi import APIRouter, BackgroundTasks, status

from garage_ebay.routes.deps import ItemDep, SessionDep, read_item
from garage_ebay.schemas import ItemRead, ResearchRequest
from garage_ebay.services.research import begin_research, run_research

router = APIRouter(tags=["research"])


@router.post(
    "/items/{item_id}/research", status_code=status.HTTP_202_ACCEPTED, response_model=ItemRead
)
def research(
    item: ItemDep, body: ResearchRequest, session: SessionDep, background: BackgroundTasks
) -> ItemRead:
    begin_research(session, item)
    background.add_task(run_research, item.id, body.hint)
    return read_item(session, item)
