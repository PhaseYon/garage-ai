from typing import Any

from mangum import Mangum

from garage_ebay.main import app
from garage_ebay.tracing import flush_monitoring, start_monitoring


def handler(event: Any, context: Any) -> dict[str, Any]:
    start_monitoring()
    try:
        return Mangum(app, lifespan="off")(event, context)
    finally:
        flush_monitoring()
