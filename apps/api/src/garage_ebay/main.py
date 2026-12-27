from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from garage_ebay.db import get_async_engine
from garage_ebay.routes import categories, exports, items, photos, preferences, research
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.research import fail_interrupted_research


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await fail_interrupted_research()
    yield
    await get_async_engine().dispose()


app = FastAPI(title="garage-ebay API", lifespan=lifespan)

for module in (items, photos, research, exports, categories, preferences):
    app.include_router(module.router)


@app.exception_handler(ItemRuleError)
def item_rule_error(_: Request, error: ItemRuleError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(error)})
