import asyncio
import base64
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
from garage_ebay.services.claude import ResearchError, SlowSearchError
from garage_ebay.services.sites import SiteBusyError
from garage_ebay.tracing import provider

PRICE = json.dumps({"reasoning": "Recent sales.", "price": 189.5, "confident": True})
Reply = Callable[..., list[dict[str, Any]]]


@pytest.fixture
def anthropic_reply(monkeypatch: pytest.MonkeyPatch) -> Reply:
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "test-key")

    def reply(
        *texts: str | dict[str, Any],
        stop_reason: str = "end_turn",
        status: int = 200,
        pauses: int = 0,
        seconds: float = 0,
    ) -> list[dict[str, Any]]:
        requests = []
        body = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": claude.HAIKU,
            "content": [
                {"type": "text", "text": text} if isinstance(text, str) else text for text in texts
            ],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        error = {"type": "error", "error": {"type": "api_error", "message": "No"}}

        async def send(_: object, request: httpx2.Request) -> httpx2.Response:
            requests.append(json.loads(request.content))
            await asyncio.sleep(seconds)
            headers = {"x-should-retry": "false"}
            paused = {"stop_reason": "pause_turn"} if len(requests) <= pauses else {}
            content = body | paused if status == 200 else error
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


def test_haiku_prices_from_good_listings(anthropic_reply: Reply) -> None:
    requests = anthropic_reply("Let me check.", PRICE)

    decision = decide(sale("180"), sale("5", used=False), sale("210", sold_on=None))

    assert decision.price == 189.5
    request = requests[0]
    facts = json.loads(request["messages"][0]["content"])
    assert request["model"] == claude.HAIKU
    assert "fallbacks" not in request
    assert [row["total_price"] for row in facts["sales"]] == ["180.00"]
    assert [row["total_price"] for row in facts["for_sale_now"]] == ["210.00"]


def test_live_listings_are_left_out_when_nobody_checked(anthropic_reply: Reply) -> None:
    requests = anthropic_reply(PRICE)

    asyncio.run(claude.decide_price({"product": "Sony"}, [sale("180")], None))

    facts = json.loads(requests[0]["messages"][0]["content"])
    assert facts.keys() == {"today", "item", "sales"}
    assert facts["sales"][0].keys() == {"title", "source", "total_price", "sold_on"}


def test_haiku_cant_search_while_deciding(anthropic_reply: Reply) -> None:
    requests = anthropic_reply(PRICE)

    decide(sale("180"))

    assert "tools" not in requests[0]


def test_a_price_of_zero_is_an_error(anthropic_reply: Reply) -> None:
    anthropic_reply(json.dumps({"reasoning": "No idea.", "price": 0, "confident": False}))

    with pytest.raises(ResearchError):
        decide(sale("180"))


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
    assert span.attributes["token_dollars"] == pytest.approx(0.0000006)


def test_haiku_writes_the_listing_from_text(anthropic_reply: Reply) -> None:
    listing: dict[str, object] = {
        "product": "Sony",
        "search": "sony",
        "title": "",
        "paragraphs": [],
        "category_path": None,
        "brand": None,
        "item_type": None,
    }
    requests = anthropic_reply(json.dumps(listing))

    asyncio.run(claude.write_listing({"condition": "new"}))

    request = requests[0]
    assert request["model"] == claude.HAIKU
    assert "fallbacks" not in request
    assert json.loads(request["messages"][0]["content"]) == {"condition": "new"}


def searched(answer: dict[str, Any]) -> list[str | dict[str, Any]]:
    page = {
        "type": "web_search_result",
        "url": "https://parts.com/1",
        "title": "Belt",
        "encrypted_content": "x",
        "page_age": None,
    }
    return [
        {"type": "server_tool_use", "id": "srv_1", "name": "web_search", "input": {"query": "a"}},
        {"type": "web_search_tool_result", "tool_use_id": "srv_1", "content": [page]},
        json.dumps(answer),
    ]


@pytest.mark.parametrize("url", ["https://parts.com/1", "https://made-up.com", None])
def test_a_weight_only_counts_if_its_page_was_really_found(
    anthropic_reply: Reply, url: str | None
) -> None:
    size = {"weight": 3, "weight_unit": "lb", "sides": [], "side_unit": "in"}
    answer = {**size, "is_packed": True, "is_exact": True, "url": url}
    requests = anthropic_reply(*searched(answer))

    parcel = asyncio.run(claude.measure_box({"product_name": "Belt"}))

    assert requests[0]["tools"] == [claude.WEB_SEARCH]
    assert (parcel is not None) == (url == "https://parts.com/1")


def test_web_prices_only_count_if_their_page_was_really_found(anthropic_reply: Reply) -> None:
    belt = {"title": "Belt", "source": "Shop", "price": 90, "currency": "EUR", "is_exact": True}
    urls = ["https://parts.com/1", "https://made-up.com"]
    requests = anthropic_reply(*searched({"listings": [{**belt, "url": url} for url in urls]}))

    found = asyncio.run(claude.search_prices({"product": "Belt"}, [], 0))

    assert requests[0]["tools"] == [{**claude.WEB_SEARCH, "max_uses": 10}]
    assert [listing.url for listing in found] == ["https://parts.com/1"]


def test_a_paused_search_goes_on_until_it_is_finished(anthropic_reply: Reply) -> None:
    requests = anthropic_reply(*searched({"listings": []}), pauses=2)

    asyncio.run(claude.search_prices({"product": "Belt"}, [], 0))

    roles = [[message["role"] for message in request["messages"]] for request in requests]
    assert roles == [["user"], ["user", "assistant"], ["user", "assistant", "assistant"]]
    assert requests[1]["messages"][1]["content"][1]["type"] == "web_search_tool_result"


def test_a_search_that_never_finishes_is_tried_again_later(anthropic_reply: Reply) -> None:
    requests = anthropic_reply(*searched({"listings": []})[:2], pauses=99)

    with pytest.raises(SlowSearchError):
        asyncio.run(claude.search_prices({"product": "Belt"}, [], 0))

    assert len(requests) == 1 + claude.MAX_PAUSES


def test_only_a_search_has_a_time_limit(
    anthropic_reply: Reply, monkeypatch: pytest.MonkeyPatch
) -> None:
    anthropic_reply(PRICE, seconds=0.05)
    monkeypatch.setattr(claude, "LONGEST_SEARCH", 0.01)

    with pytest.raises(SlowSearchError):
        asyncio.run(claude.search_prices({"product": "Belt"}, [], 0))

    assert decide(sale("180")).price == 189.5


def test_haiku_reads_every_label_photo_at_once(anthropic_reply: Reply) -> None:
    requests = anthropic_reply(json.dumps({"product": "HP 653957-001", "condition": "new"}))

    label = asyncio.run(claude.read_label([b"photo", b"side"]))

    request = requests[0]
    images = request["messages"][0]["content"]
    assert label.product == "HP 653957-001"
    assert request["model"] == claude.HAIKU
    assert request["tools"] == [claude.WEB_SEARCH]
    photos = [base64.b64decode(image["source"]["data"]) for image in images]
    assert photos == [b"photo", b"side"]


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
