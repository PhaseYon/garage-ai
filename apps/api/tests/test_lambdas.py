import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from garage_ebay.lambdas import api

WAKE_UP = """
import sys
from garage_ebay.lambdas import api
from garage_ebay.tracing import start_monitoring
start_monitoring()
sys.exit("anthropic" in sys.modules)
"""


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


def test_waking_the_api_never_loads_claude(tmp_path: Path) -> None:
    settings = {"DATABASE_URL": "postgresql+psycopg://", "SENTRY_DSN": "https://key@127.0.0.1/1"}

    subprocess.run([sys.executable, "-c", WAKE_UP], cwd=tmp_path, env=settings, check=True)
