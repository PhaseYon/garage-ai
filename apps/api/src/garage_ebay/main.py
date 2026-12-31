import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from garage_ebay.db import get_async_engine, in_session
from garage_ebay.routes import categories, exports, items, members, photos, preferences, research
from garage_ebay.routes.access import check_access
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.photos import InvalidImageError
from garage_ebay.services.queue import requeue_interrupted, run_queue
from garage_ebay.services.research import run_research
from garage_ebay.tracing import provider, start_monitoring


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    start_monitoring()
    await in_session(requeue_interrupted)
    worker = asyncio.create_task(run_queue(run_research))
    yield
    worker.cancel()
    with suppress(asyncio.CancelledError):
        await worker
    await get_async_engine().dispose()
    await asyncio.to_thread(provider.force_flush)


app = FastAPI(title="garage-ebay API", lifespan=lifespan)

for module in (items, photos, research, exports, categories, preferences, members):
    app.include_router(module.router, dependencies=[Depends(check_access)])


@app.exception_handler(ItemRuleError)
def item_rule_error(_: Request, error: ItemRuleError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, 409)


@app.exception_handler(InvalidImageError)
def invalid_image_error(_: Request, __: InvalidImageError) -> JSONResponse:
    message = "This file isn't a photo we can read. Use a JPEG, PNG or WebP."
    return JSONResponse({"detail": message}, 422)
