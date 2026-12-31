import asyncio
import uuid
from typing import Any

from garage_ebay.services.research import price_box
from garage_ebay.tracing import flush_monitoring, start_monitoring

runner = asyncio.Runner()


def handler(event: Any, _: Any) -> None:
    start_monitoring()
    try:
        for message in event["Records"]:
            runner.run(price_box(uuid.UUID(message["body"])))
    finally:
        flush_monitoring()
