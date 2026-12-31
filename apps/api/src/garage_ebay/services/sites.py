import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from garage_ebay.db import in_session
from garage_ebay.models import SiteLimit
from garage_ebay.tracing import tracer

WINDOW = timedelta(seconds=61)
MONTHLY_LIMIT_CODES = {"quota_exceeded", "quota_reached"}

logger = logging.getLogger(__name__)


class SiteError(Exception):
    def __init__(self, until: datetime | None = None) -> None:
        self.until = until or datetime.now(UTC) + timedelta(minutes=1)


class SiteBusyError(SiteError):
    pass


class SiteUnavailableError(SiteError):
    pass


def lock_limit(session: Session, site: str) -> SiteLimit:
    session.execute(insert(SiteLimit).values(site=site).on_conflict_do_nothing())
    return session.get_one(SiteLimit, site, with_for_update=True)


def take_turn(session: Session, site: str, per_minute: int) -> float:
    limit = lock_limit(session, site)
    now = datetime.now(UTC)
    if limit.paused_until and limit.paused_until > now:
        kind = SiteUnavailableError if limit.month_used_up else SiteBusyError
        raise kind(limit.paused_until)
    recent = [sent for sent in limit.sent_at if sent > now - WINDOW]
    if len(recent) >= per_minute:
        return (recent[0] + WINDOW - now).total_seconds()
    limit.sent_at = [*recent, now]
    session.commit()
    return 0


def pause(session: Session, site: str, error: SiteError) -> None:
    limit = lock_limit(session, site)
    limit.paused_until = error.until
    limit.month_used_up = isinstance(error, SiteUnavailableError)
    session.commit()


class Site:
    def __init__(self, name: str, url: str, *, per_minute: int) -> None:
        self.name = name
        self.client = httpx.AsyncClient(base_url=url, timeout=60)
        self._per_minute = per_minute

    async def get(
        self, path: str, headers: dict[str, str] | None = None, **params: str | int
    ) -> httpx.Response:
        while wait := await in_session(take_turn, self.name, self._per_minute):
            await asyncio.sleep(wait)
        with tracer.start_as_current_span(self.name, attributes=dict(params)) as span:
            try:
                response = await self.client.get(path, headers=headers, params=params)
            except httpx.HTTPError as error:
                logger.warning("%s can't be reached: %r", self.name, error)
                raise SiteUnavailableError from error
            span.set_attribute("status", response.status_code)
        if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
            limit = _limit_reached(response)
            await in_session(pause, self.name, limit)
            logger.warning("%s is paused until %s", self.name, limit.until)
            raise limit
        return response

    async def get_json(self, path: str, headers: dict[str, str], **params: str | int) -> Any:
        response = await self.get(path, headers, **params)
        if not response.is_success:
            logger.warning("%s answered with status %s", self.name, response.status_code)
            raise SiteUnavailableError
        return _body(response)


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
