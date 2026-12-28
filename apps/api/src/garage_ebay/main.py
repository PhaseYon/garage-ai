import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from garage_ebay.db import get_async_engine, in_session
from garage_ebay.routes import categories, exports, items, photos, preferences, research
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.queue import requeue_interrupted, run_queue
from garage_ebay.services.research import run_research


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await in_session(requeue_interrupted)
    worker = asyncio.create_task(run_queue(run_research))
    yield
    worker.cancel()
    with suppress(asyncio.CancelledError):
        await worker
    await get_async_engine().dispose()


app = FastAPI(title="garage-ebay API", lifespan=lifespan)

for module in (items, photos, research, exports, categories, preferences):
    app.include_router(module.router)


@app.exception_handler(ItemRuleError)
def item_rule_error(_: Request, error: ItemRuleError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 409)
