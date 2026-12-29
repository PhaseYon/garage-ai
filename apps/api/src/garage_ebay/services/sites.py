import asyncio
import logging
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from garage_ebay.tracing import tracer

WINDOW_SECONDS = 61
MONTHLY_LIMIT_CODES = {"quota_exceeded", "quota_reached"}

logger = logging.getLogger(__name__)


class SiteError(Exception):
    def __init__(self, until: datetime | None = None) -> None:
        self.until = until or datetime.now(UTC) + timedelta(minutes=1)


class SiteBusyError(SiteError):
    pass


class SiteUnavailableError(SiteError):
    pass


class Site:
    def __init__(self, name: str, url: str, *, per_minute: int, at_once: int) -> None:
        self.name = name
        self.client = httpx.AsyncClient(base_url=url, timeout=60)
        self._per_minute = per_minute
        self._sent: deque[float] = deque()
        self._line = asyncio.Lock()
        self._slots = asyncio.Semaphore(at_once)
        self._pause: SiteError | None = None

    async def get(
        self, path: str, headers: dict[str, str] | None = None, **params: str | int
    ) -> httpx.Response:
        async with self._slots:
            await self._wait_for_turn()
            with tracer.start_as_current_span(self.name, attributes=dict(params)) as span:
                try:
                    response = await self.client.get(path, headers=headers, params=params)
                except httpx.HTTPError as error:
                    logger.warning("%s can't be reached: %r", self.name, error)
                    raise SiteUnavailableError from error
                span.set_attribute("status", response.status_code)
        if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
            self._pause = _limit_reached(response)
            logger.warning("%s is paused until %s", self.name, self._pause.until)
            raise self._pause
        return response

    async def get_json(self, path: str, headers: dict[str, str], **params: str | int) -> Any:
        response = await self.get(path, headers, **params)
        if not response.is_success:
            logger.warning("%s answered with status %s", self.name, response.status_code)
            raise SiteUnavailableError
        return _body(response)

    async def _wait_for_turn(self) -> None:
        async with self._line:
            while True:
                if self._pause and self._pause.until > datetime.now(UTC):
                    raise type(self._pause)(self._pause.until)
                now = time.monotonic()
                while self._sent and self._sent[0] <= now - WINDOW_SECONDS:
                    self._sent.popleft()
                if len(self._sent) < self._per_minute:
                    self._sent.append(now)
                    return
                await asyncio.sleep(self._sent[0] + WINDOW_SECONDS - now)


def _limit_reached(response: httpx.Response) -> SiteError:
    body = _body(response)
    now = datetime.now(UTC)
    until = None
    if seconds := response.headers.get("Retry-After"):
        until = now + timedelta(seconds=float(seconds))
    elif reset := response.headers.get("X-RateLimit-Reset"):
        until = datetime.fromtimestamp(float(reset), UTC)
    if {body.get("code"), body.get("error")} & MONTHLY_LIMIT_CODES:
        next_month = (now.replace(day=1) + timedelta(days=32)).replace(day=1, hour=0, minute=0)
        return SiteUnavailableError(until or next_month)
    return SiteBusyError(until)


def _body(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}
