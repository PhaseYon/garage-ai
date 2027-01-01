from collections.abc import Mapping

from pydantic import BaseModel
from sqlalchemy.orm import Session

from garage_ebay.models import CategoryFields

DETAIL_LIMIT = 65
OWN_COLUMNS = {"Brand", "Type"}


class CategoryRules(BaseModel):
    required: list[str]
    suggestions: dict[str, list[str]]


def find_rules(session: Session, category_id: str | None) -> CategoryRules:
    row = session.get(CategoryFields, category_id) if category_id else None
    if row is None:
        return CategoryRules(required=[], suggestions={})
    return as_rules(row.required, row.suggestions)


def as_rules(required: list[str], suggestions: dict[str, list[str]]) -> CategoryRules:
    return CategoryRules(
        required=[name for name in required if name not in OWN_COLUMNS],
        suggestions={k: v for k, v in suggestions.items() if k not in OWN_COLUMNS},
    )


def fit_specifics(rules: CategoryRules, values: Mapping[str, str | None]) -> dict[str, str | None]:
    fitted: dict[str, str | None] = dict.fromkeys(rules.required)
    for name in [*rules.required, *rules.suggestions]:
        value = (values.get(name) or "").strip()
        if value and len(value) <= DETAIL_LIMIT:
            same = (s for s in rules.suggestions.get(name, []) if s.lower() == value.lower())
            fitted[name] = next(same, value)
    return fitted
