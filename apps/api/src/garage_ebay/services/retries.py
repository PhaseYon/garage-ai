from sqlalchemy.orm import Session

from garage_ebay.models import Item
from garage_ebay.services.items import RESEARCHING, ItemRuleError, lock_editable, save_edit
from garage_ebay.services.photos import delete_rows
from garage_ebay.services.queue import enqueue
from garage_ebay.services.shipping import SIZE_FIELDS

RESULTS = (
    "product_name",
    "title",
    "description",
    "category_id",
    "brand",
    "item_type",
    "specifics",
    "condition",
    "market_price",
    "final_price",
    "research_state",
    "research_error",
    "size_source",
    *SIZE_FIELDS,
)


def start_retry(session: Session, item: Item) -> None:
    session.refresh(item, with_for_update=True)
    last = item.latest_retry
    if item.research_state in RESEARCHING or (last and last.research_state in RESEARCHING):
        raise ItemRuleError(f"Box {item.number} is still being priced.")
    if not item.label_count and not item.product_name:
        raise ItemRuleError(f"Box {item.number} has no label photo to read.")
    if last:
        delete_rows(session, [last.id])
    retry = Item(
        retry_of_id=item.id,
        garage_id=item.garage_id,
        number=item.number,
        condition=item.condition,
        discount_percent=item.discount_percent,
        label_count=item.label_count,
        product_name=None if item.label_count else item.product_name,
    )
    session.add(retry)
    session.flush()
    enqueue(session, retry)
    session.refresh(item)


def swap_results(session: Session, item: Item) -> None:
    lock_editable(session, item)
    retry = item.latest_retry
    if not retry or {item.research_state, retry.research_state} & RESEARCHING:
        raise ItemRuleError(f"Box {item.number} has no finished retry.")
    for name in RESULTS:
        ours, theirs = getattr(item, name), getattr(retry, name)
        setattr(item, name, theirs)
        setattr(retry, name, ours)
    item.price_runs, retry.price_runs = list(retry.price_runs), list(item.price_runs)
    save_edit(session, item)
