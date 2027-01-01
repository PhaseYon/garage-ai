from collections.abc import Callable, Iterator
from contextlib import contextmanager
from unittest.mock import patch

import httpx

from garage_ebay.services import market, sites
from garage_ebay.services.sites import Site

DOLLARS_PER_RAND = 0.05577

Answer = Callable[[httpx.Request], httpx.Response]


def fake_client(answer: Answer) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url="https://mock.test", transport=httpx.MockTransport(answer))


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"Evals never call {request.url.host}")


def rand_rate(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/v2/rate/ZAR/USD":
        return httpx.Response(200, json={"rate": DOLLARS_PER_RAND})
    return httpx.Response(404, json={})


for site in (market.SOLDCOMPS, market.COMPSAPI, market.RATES):
    site.client = fake_client(refuse)


@contextmanager
def mocked_site(site: Site, answer: Answer) -> Iterator[None]:
    with (
        patch.object(site, "client", fake_client(answer)),
        patch.object(sites, "take_turn", lambda *_: 0),
    ):
        yield
