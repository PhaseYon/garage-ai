import csv
import html
import io
import re
import uuid
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from garage_ebay.models import Condition, Export, Item, ItemStatus
from garage_ebay.services.items import ItemRuleError, same_product_codes

HEADER = (Path(__file__).parents[1] / "data/draft-header.csv").read_bytes().decode()
CONDITION_IDS = {Condition.NEW: "NEW", Condition.USED: "USED"}
SAFE_TAG = re.compile(r"&lt;(/?(?:p|br|ul|li|b))(?:\s(?:(?!&[lg]t;).)*|/)?&gt;", re.IGNORECASE)


def one_line(text: str) -> str:
    return " ".join(text.split()).lstrip("=@ ")


def safe_html(text: str) -> str:
    escaped = html.escape(one_line(html.unescape(text)), quote=False)
    return SAFE_TAG.sub(r"<\1>", escaped)


def upc_a(barcode: str) -> str:
    return next((code for code in same_product_codes(barcode) if len(code) == 12), "")


def draft_row(item: Item) -> dict[str, object]:
    return {
        "Action": "Draft",
        "Custom label (SKU)": item.sku,
        "Category ID": item.category_id,
        "Title": one_line(item.title or ""),
        "UPC": upc_a(item.upc),
        "Price": item.final_price,
        "Quantity": 1,
        "Condition ID": CONDITION_IDS.get(item.condition),
        "Description": safe_html(item.description or ""),
        "Format": "FixedPrice",
    }


def build_csv(items: Sequence[Item]) -> str:
    action, *columns = next(csv.reader([HEADER.splitlines()[-1]]))
    output = io.StringIO(newline="")
    output.write(HEADER)
    writer = csv.DictWriter(output, [action.partition("(")[0], *columns])
    writer.writerows(draft_row(item) for item in items)
    return output.getvalue()


def create_export(session: Session) -> Export:
    items = session.scalars(
        select(Item)
        .where(Item.status == ItemStatus.APPROVED)
        .order_by(Item.created_at, Item.id)
        .with_for_update()
    ).all()
    if not items:
        raise ItemRuleError("There are no approved items to export.")
    export = Export(item_count=len(items), content=build_csv(items))
    session.add(export)
    session.flush()
    for item in items:
        item.export_id = export.id
        item.status = ItemStatus.EXPORTED
    session.commit()
    return export


def list_exports(session: Session) -> Sequence[Export]:
    return session.scalars(
        select(Export).order_by(Export.created_at.desc(), Export.id.desc())
    ).all()


def get_export(session: Session, export_id: uuid.UUID) -> Export | None:
    return session.get(Export, export_id)


def file_name(export: Export) -> str:
    return f"ebay-drafts-{export.created_at.astimezone():%Y-%m-%d}-{export.item_count}-items.csv"
