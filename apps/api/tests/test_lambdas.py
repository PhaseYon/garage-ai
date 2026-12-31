import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from garage_ebay.lambdas import api


def request(method: str, path: str, body: object = None) -> dict[str, Any]:
    return api.handler(
        {
            "version": "2.0",
            "routeKey": "$default",
            "rawPath": path,
            "rawQueryString": "",
            "headers": {"content-type": "application/json"},
            "requestContext": {"http": {"method": method, "path": path, "sourceIp": "1.1.1.1"}},
            "body": json.dumps(body),
            "isBase64Encoded": False,
        },
        None,
    )


@pytest.mark.usefixtures("aws")
def test_the_api_lambda_answers_requests(client: TestClient) -> None:
    first = request("POST", "/items/scan", {"product_name": "HP 652583-B21"})
    second = request("GET", "/items")

    assert (first["statusCode"], second["statusCode"]) == (201, 200)
    assert [item["product_name"] for item in json.loads(second["body"])] == ["HP 652583-B21"]
