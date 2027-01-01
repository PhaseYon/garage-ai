import logging
import math
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import boto3
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, ResearchState
from garage_ebay.services.items import (
    RESEARCHING,
    ItemRuleError,
    lock_editable,
    refresh_draft_status,
)

BOXES_AT_ONCE = 4
LONGEST_RUN = timedelta(minutes=5)
SQS_DELAY_SECONDS = 1, 900
MAX_TRIES = 3
FAILURES_BEFORE_ALARM = 3
TOO_BUSY = "Claude or a lookup site stayed too busy."
KEPT_STOPPING = "The research stopped partway 3 times."
FINISHED = {ResearchState.READY, ResearchState.LOW_CONFIDENCE, ResearchState.FAILED}

logger = logging.getLogger(__name__)


@lru_cache
def sqs_client() -> Any:
    return boto3.client("sqs", region_name=get_settings().aws_region)


def send(item: Item, start_at: datetime) -> None:
    queue_url = get_settings().queue_url
    if not queue_url:
        return
    shortest, longest = SQS_DELAY_SECONDS
    wait = math.ceil((start_at - datetime.now(UTC)).total_seconds())
    sqs_client().send_message(
        QueueUrl=queue_url,
        MessageBody=str(item.id),
        DelaySeconds=min(max(wait, shortest), longest),
    )


def enqueue(session: Session, item: Item, start_at: datetime | None = None) -> None:
    item.research_state = ResearchState.WAITING
    item.research_at = start_at or datetime.now(UTC)
    refresh_draft_status(item)
    session.flush()
    send(item, item.research_at)
    session.commit()


def start_over(session: Session, item: Item, product_name: str | None = None) -> None:
    item.product_name = product_name
    item.label_read = product_name is not None
    item.research_findings = None
    item.research_error = None
    item.research_tries = 0
    enqueue(session, item)


def name_product(session: Session, item: Item, product_name: str) -> None:
    lock_editable(session, item)
    if item.research_state is ResearchState.RUNNING:
        raise ItemRuleError("This item is already being researched.")
    if item.price_runs:
        raise ItemRuleError("This item already has a price. Edit it instead.")
    start_over(session, item, product_name)


def claim(session: Session, item_id: uuid.UUID) -> bool:
    item = session.get(Item, item_id, with_for_update=True)
    if item is None or item.research_state not in RESEARCHING:
        return False
    now = datetime.now(UTC)
    if item.research_at and item.research_at > now:
        send(item, item.research_at)
        return False
    if item.research_tries >= MAX_TRIES:
        mark_failed(session, item_id, KEPT_STOPPING)
        return False
    item.research_state = ResearchState.RUNNING
    item.research_tries += 1
    item.research_at = now + LONGEST_RUN
    session.commit()
    return True


def due_boxes(session: Session) -> Sequence[uuid.UUID]:
    running = session.scalar(
        select(func.count()).where(
            Item.research_state == ResearchState.RUNNING, Item.research_at > func.now()
        )
    )
    return session.scalars(
        select(Item.id)
        .where(Item.research_state.in_(RESEARCHING), Item.research_at <= func.now())
        .order_by(Item.research_at)
        .limit(max(BOXES_AT_ONCE - (running or 0), 0))
    ).all()


def put_back(session: Session, item_id: uuid.UUID, until: datetime) -> None:
    item = session.get(Item, item_id, with_for_update=True)
    if item is None:
        return
    if item.research_tries >= MAX_TRIES:
        return mark_failed(session, item_id, TOO_BUSY)
    enqueue(session, item, until)


def mark_failed(session: Session, item_id: uuid.UUID, message: str) -> None:
    item = session.get(Item, item_id, with_for_update=True)
    if item is None:
        return
    item.research_state = ResearchState.FAILED
    item.research_error = message
    session.commit()
    latest = session.scalars(
        select(Item.research_state)
        .where(Item.research_state.in_(FINISHED))
        .order_by(Item.research_at.desc())
        .limit(FAILURES_BEFORE_ALARM)
    ).all()
    if latest.count(ResearchState.FAILED) == FAILURES_BEFORE_ALARM:
        logger.error("%s boxes failed in a row. Latest: %s", FAILURES_BEFORE_ALARM, message)
