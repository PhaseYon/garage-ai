import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from garage_ebay.config import get_settings
from garage_ebay.schemas import Comparable
from garage_ebay.services import claude
from garage_ebay.services.claude import ResearchError
from garage_ebay.services.sites import SiteBusyError
from garage_ebay.tracing import provider

PRICE = json.dumps({"reasoning": "Three recent sales.", "price": 189.5, "web_listings": []})
Reply = Callable[..., list[dict[str, Any]]]


@pytest.fixture
def anthropic_reply(monkeypatch: pytest.MonkeyPatch) -> Reply:
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "test-key")

    def reply(
        *texts: str, stop_reason: str = "end_turn", status: int = 200
    ) -> list[dict[str, Any]]:
        requests = []
        body = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": claude.SONNET,
            "content": [{"type": "text", "text": text} for text in texts],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        error = {"type": "error", "error": {"type": "api_error", "message": "No"}}

        async def send(_: object, request: httpx2.Request) -> httpx2.Response:
            requests.append(json.loads(request.content))
            headers = {"x-should-retry": "false"}
            content = body if status == 200 else error
            return httpx2.Response(status, json=content, headers=headers, request=request)

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", send)
        return requests

    return reply


def sale(price: str, **changes: object) -> Comparable:
    return Comparable.model_validate(
        {
            "title": "Sony WH-1000XM4",
            "url": "https://www.ebay.com/itm/1",
            "source": "SoldComps",
            "total_price": price,
            "sold_on": "2026-12-20",
            **changes,
        }
    )


def decide(*comparables: Comparable) -> claude.PriceDecision:
    return asyncio.run(claude.decide_price({"product": "Sony"}, comparables, 12))


def test_sonnet_prices_from_good_listings(anthropic_reply: Reply) -> None:
    requests = anthropic_reply("Let me check.", PRICE)

    decision = decide(sale("180"), sale("5", used=False), sale("210", sold_on=None))

    assert decision.price == 189.5
    request = requests[0]
    facts = json.loads(request["messages"][0]["content"])
    assert request["model"] == claude.SONNET
    assert request["fallbacks"] == "default"
    assert [row["total_price"] for row in facts["sales"]] == ["180.00"]
    assert [row["total_price"] for row in facts["for_sale_now"]] == ["210.00"]


@pytest.mark.parametrize(
    ("comparables", "can_search"),
    [
        ([], True),
        ([sale("180"), sale("190")], True),
        ([sale("180"), sale("190"), sale("5", used=False)], True),
        ([sale("180"), sale("190"), sale("210", sold_on=None)], True),
        ([sale("180"), sale("190"), sale("200")], False),
    ],
)
def test_sonnet_can_search_only_with_too_few_good_sales(
    anthropic_reply: Reply, comparables: list[Comparable], can_search: bool
) -> None:
    requests = anthropic_reply(PRICE)

    decide(*comparables)

    tools = requests[0].get("tools", [])
    assert [tool["max_uses"] for tool in tools] == ([3] if can_search else [])


def test_a_trace_records_the_answer_and_its_cost(anthropic_reply: Reply) -> None:
    anthropic_reply(PRICE)
    saved = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(saved))

    decide(sale("180"))

    (span,) = saved.get_finished_spans()
    assert span.attributes
    assert span.name == "claude PriceDecision"
    assert "189.5" in str(span.attributes["answer"])
    assert (span.attributes["input_tokens"], span.attributes["output_tokens"]) == (1, 1)
    assert span.attributes["token_dollars"] == pytest.approx(0.000012)


def test_haiku_writes_the_listing_from_text(anthropic_reply: Reply) -> None:
    listing: dict[str, object] = {
        "product": "Sony",
        "search": "sony",
        "title": "",
        "paragraphs": [],
        "category_path": None,
    }
    requests = anthropic_reply(json.dumps(listing))

    asyncio.run(claude.write_listing({"condition": "new"}))

    request = requests[0]
    assert request["model"] == claude.HAIKU
    assert "fallbacks" not in request
    assert json.loads(request["messages"][0]["content"]) == {"condition": "new"}


def test_bad_matches_change_no_prices(anthropic_reply: Reply) -> None:
    rows = [{"row": 1, "reason": "For parts"}, {"row": 9, "reason": "Doesn't exist"}]
    anthropic_reply(json.dumps({"bad_matches": rows}))
    comparables = [sale("180"), sale("20")]

    asyncio.run(claude.mark_bad_matches({}, comparables))

    assert comparables == [sale("180"), sale("20", used=False, reason="For parts")]


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_unusable_answers_are_explained(anthropic_reply: Reply, stop_reason: str) -> None:
    anthropic_reply('{"reasoning": "Thr', stop_reason=stop_reason)

    with pytest.raises(ResearchError):
        decide()


@pytest.mark.parametrize(
    ("status", "error"),
    [(400, ResearchError), (401, ResearchError), (429, SiteBusyError), (500, ResearchError)],
)
def test_anthropic_errors_are_explained(
    anthropic_reply: Reply, status: int, error: type[Exception]
) -> None:
    anthropic_reply(status=status)

    with pytest.raises(error):
        decide()


def test_a_missing_key_is_explained() -> None:
    with pytest.raises(ResearchError, match=r"apps/api/\.env"):
        decide()
