"""Item endpoints. Thin: they check input, call the service and shape the response.

FastAPI reads each function's parameters to know where data comes from: a Pydantic
model is the JSON body, `{item_id}` in the path is a path parameter, and anything
else is a query parameter (?limit=10).
"""

# What: Python's UUID type.
# Used for: the {item_id} path parameter.
# Why: FastAPI converts the URL text to a UUID and replies 422 if it isn't one.
import uuid

# What: a way to attach extra information to a type hint.
# Used for: SessionDep, and the limits on ?limit= and ?offset= below.
# Why: the type stays plain (int, Session) for mypy, and FastAPI reads the extras.
# Syntax: Annotated[int, Query(ge=1)] -> "an int, and FastAPI: it must be >= 1".
from typing import Annotated

# What: FastAPI's tools for endpoints.
# Used for: APIRouter = a group of endpoints. Depends = inject a value (the DB session).
#   HTTPException = reply with an error. Query = rules for ?param=. status = named codes.
# Why: status.HTTP_404_NOT_FOUND reads better than a bare 404.
from fastapi import APIRouter, Depends, HTTPException, Query, status

# What: a response whose status code and JSON we set ourselves.
# Used for: the 409 duplicate warning.
# Why: the endpoint's normal response shape is ItemRead; the warning is a different shape.
from fastapi.responses import JSONResponse

# What: the database session type.
# Used for: the type in SessionDep.
# Why: type hint only; get_session creates the actual session.
from sqlalchemy.orm import Session

# What: our session provider, schemas and item rules.
# Used for: every endpoint below.
# Why: `services import items as item_service` avoids a name clash with this file's
#   functions (list_items, get_item exist in both).
from garage_ebay.db import get_session
from garage_ebay.schemas import DuplicateWarning, ItemRead, ScanRequest
from garage_ebay.services import items as item_service

# What: the group of /items endpoints.
# Used for: main.py adds it to the app with one line.
# Why: prefix="/items" means each route below only writes its own part, e.g. "/scan".
#   tags=["items"] groups them under "items" on the /docs page.
router = APIRouter(prefix="/items", tags=["items"])

# What: shorthand for "a database session, provided by FastAPI".
# Used for: any endpoint parameter typed SessionDep gets a fresh session per request.
# Why: tests swap get_session for a test database without touching the endpoints.
# Syntax: Depends(get_session) -> FastAPI calls get_session() and passes in its result.
SessionDep = Annotated[Session, Depends(get_session)]


# What: POST /items/scan: save a scanned box.
# Used for: the scan screen. {"upc": "012345678905"} -> 201 with the new item.
# Why: 409 on an active duplicate, so you decide; nothing is saved until you confirm.
# Syntax: @router.post(...) registers the function below as the endpoint.
#   response_model / responses describe the replies on /docs.
@router.post(
    "/scan",
    status_code=status.HTTP_201_CREATED,  # 201 = something was created
    response_model=ItemRead,
    responses={status.HTTP_409_CONFLICT: {"model": DuplicateWarning}},
)
def scan(body: ScanRequest, session: SessionDep) -> ItemRead | JSONResponse:
    """Save a scanned box.

    If an active item already has this barcode, nothing is saved and you get 409 with
    the existing items. Send the scan again with `confirm_duplicate: true` to save it.
    """
    result = item_service.scan_item(session, body.upc, confirm_duplicate=body.confirm_duplicate)
    if result.item is None:
        warning = DuplicateWarning(
            message="An active item already has this barcode.",
            existing_items=[ItemRead.model_validate(i) for i in result.duplicates],
        )
        # Syntax: model_dump(mode="json") -> a dict of JSON-safe values
        #   (ids, dates and decimals become strings).
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content=warning.model_dump(mode="json")
        )
    return ItemRead.model_validate(result.item)  # database Item -> API shape


# What: GET /items: list items, newest first.
# Used for: the dashboard. GET /items?limit=20&offset=20 -> the second page of 20.
# Why: ge/le limits (>= 1, <= 200) stop huge requests; bad values get 422 automatically.
# Syntax: "" = the prefix itself, so this is GET /items. Parameters with defaults
#   (= 100) are optional query parameters.
@router.get("", response_model=list[ItemRead])
def list_items(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ItemRead]:
    """Items, newest first."""
    rows = item_service.list_items(session, limit=limit, offset=offset)
    return [ItemRead.model_validate(i) for i in rows]


# What: GET /items/{item_id}: one item.
# Used for: an item's detail page. Unknown id -> 404; malformed id -> 422.
# Why: raising HTTPException stops the endpoint and sends the error straight away.
# Syntax: {item_id} in the path is passed in as the item_id parameter.
@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: uuid.UUID, session: SessionDep) -> ItemRead:
    """One item by id."""
    item = item_service.get_item(session, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return ItemRead.model_validate(item)
