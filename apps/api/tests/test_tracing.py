import logging
from datetime import UTC, datetime, timedelta

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from garage_ebay import tracing
from garage_ebay.models import Garage, ResearchState, Span
from garage_ebay.services.queue import mark_failed
from garage_ebay.tracing import PostgresExporter
from tests.conftest import add_item


def test_traces_are_saved_with_their_errors(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tracing, "get_engine", lambda: engine)
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(PostgresExporter()))
    tracer = provider.get_tracer("test")

    with (
        pytest.raises(ValueError, match="No"),
        tracer.start_as_current_span("research", attributes={"item_id": "1"}),
    ):
        with tracer.start_as_current_span("SoldComps"):
            pass
        raise ValueError("No")

    with Session(engine) as session:
        research, lookup = session.scalars(select(Span).order_by(Span.name))
        assert lookup.parent_id == research.id
        assert (lookup.trace_id, lookup.error) == (research.trace_id, None)
        assert "No" in str(research.error)
        assert research.attributes == {"item_id": "1"}
        session.execute(text("TRUNCATE spans"))
        session.commit()


def test_three_failures_in_a_row_raise_the_alarm(
    session: Session, garage: Garage, caplog: pytest.LogCaptureFixture
) -> None:
    now = datetime.now(UTC)
    outcomes = [ResearchState.FAILED, ResearchState.READY, *[ResearchState.RUNNING] * 3]
    items = [
        add_item(session, garage, research_state=state, research_at=now + timedelta(seconds=second))
        for second, state in enumerate(outcomes)
    ]
    alarms = []
    for item in items[2:]:
        mark_failed(session, item.id, "Claude is down.")
        alarms.append([r.getMessage() for r in caplog.records if r.levelno == logging.ERROR])

    assert alarms == [[], [], ["3 boxes failed in a row. Latest: Claude is down."]]
