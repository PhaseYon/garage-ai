import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from functools import lru_cache

import sentry_sdk
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.util.re import parse_env_headers
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.db import get_engine
from garage_ebay.models import Span

NAME = "garage-ebay"

logger = logging.getLogger(__name__)
provider = TracerProvider(resource=Resource.create({SERVICE_NAME: NAME}))
tracer = provider.get_tracer(NAME)


def _time(nanoseconds: int | None) -> datetime:
    return datetime.fromtimestamp((nanoseconds or 0) / 1e9, UTC)


def to_row(span: ReadableSpan) -> Span:
    context = span.get_span_context()
    assert context
    return Span(
        id=trace.format_span_id(context.span_id),
        trace_id=trace.format_trace_id(context.trace_id),
        parent_id=trace.format_span_id(span.parent.span_id) if span.parent else None,
        name=span.name,
        started_at=_time(span.start_time),
        ended_at=_time(span.end_time),
        error=None if span.status.is_ok else span.status.description or "Failed",
        attributes=dict(span.attributes or {}),
    )


class PostgresExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            with Session(get_engine()) as session:
                session.add_all(to_row(span) for span in spans)
                session.commit()
        except SQLAlchemyError:
            logger.warning("Couldn't save traces", exc_info=True)
            return SpanExportResult.FAILURE
        return SpanExportResult.SUCCESS


@lru_cache
def start_monitoring() -> None:
    settings = get_settings()
    provider.add_span_processor(BatchSpanProcessor(PostgresExporter()))
    if settings.otel_exporter_otlp_endpoint:
        grafana = OTLPSpanExporter(
            endpoint=f"{settings.otel_exporter_otlp_endpoint.rstrip('/')}/v1/traces",
            headers=parse_env_headers(settings.otel_exporter_otlp_headers, liberal=True),
        )
        provider.add_span_processor(BatchSpanProcessor(grafana))
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            auto_enabling_integrations=False,
            integrations=[
                LoggingIntegration(level=None, event_level=logging.ERROR),
                StarletteIntegration(),
                FastApiIntegration(),
            ],
            data_collection={
                "user_info": False,
                "cookies": {"mode": "off"},
                "http_headers": {"request": {"mode": "off"}},
                "http_bodies": [],
                "gen_ai": {"inputs": False, "outputs": False},
                "stack_frame_variables": False,
            },
        )


def flush_monitoring() -> None:
    provider.force_flush()
    sentry_sdk.flush()
