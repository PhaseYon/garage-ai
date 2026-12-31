import asyncio
import logging

from garage_ebay.db import in_session
from garage_ebay.services.queue import due_boxes
from garage_ebay.services.research import price_box
from garage_ebay.tracing import start_monitoring

IDLE_SECONDS = 1

logger = logging.getLogger(__name__)


async def run_worker() -> None:
    boxes: set[asyncio.Task[None]] = set()
    while True:
        try:
            for item_id in await in_session(due_boxes):
                box = asyncio.create_task(price_box(item_id))
                boxes.add(box)
                box.add_done_callback(boxes.discard)
        except Exception:
            logger.exception("Couldn't read the queue")
        await asyncio.sleep(IDLE_SECONDS)


if __name__ == "__main__":
    start_monitoring()
    asyncio.run(run_worker())
