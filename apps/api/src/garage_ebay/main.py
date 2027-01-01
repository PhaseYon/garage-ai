from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from garage_ebay.routes import (
    categories,
    exports,
    garages,
    items,
    members,
    photos,
    research,
    uploads,
)
from garage_ebay.routes.access import check_access
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.limits import TooManyError
from garage_ebay.services.photos import InvalidImageError
from garage_ebay.tracing import start_monitoring


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    start_monitoring()
    yield


app = FastAPI(title="garage-ebay API", lifespan=lifespan)

for module in (uploads, items, photos, research, exports, categories, garages, members):
    app.include_router(module.router, dependencies=[Depends(check_access)])


@app.exception_handler(ItemRuleError)
def item_rule_error(_: Request, error: ItemRuleError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 409)


@app.exception_handler(TooManyError)
def too_many_error(_: Request, error: TooManyError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 429, {"Retry-After": str(error.wait_seconds)})


@app.exception_handler(InvalidImageError)
def invalid_image_error(_: Request, __: InvalidImageError) -> JSONResponse:
    message = "This file isn't a photo we can read. Use a JPEG, PNG or WebP."
    return JSONResponse({"detail": message}, 422)
