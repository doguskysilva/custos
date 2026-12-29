import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from src.dependencies import get_fraud_client
from src.main import api
from src.repository import transaction_by_id
from tests.fakes import fraud_client_for

PAYLOAD = {
    "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    "amount": 42,
    "origin": "app",
}


def answer_with(handler):
    api.dependency_overrides[get_fraud_client] = lambda: fraud_client_for(handler)


def verdict(status: str):
    def handler(request: httpx.Request) -> httpx.Response:
        transaction_id = json.loads(request.content)["transaction_id"]
        return httpx.Response(
            200, json={"transaction_id": transaction_id, "status": status}
        )

    return handler


def test_approved_transaction_is_saved_as_approved(
    client: TestClient, get_database_override
):
    answer_with(verdict("approved"))

    response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    stored = transaction_by_id(response.json()["id"], get_database_override)
    assert stored.status == "approved"


def test_discarded_transaction_is_saved_as_discarded(
    client: TestClient, get_database_override
):
    answer_with(verdict("discarded"))

    response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["status"] == "discarded"
    stored = transaction_by_id(response.json()["id"], get_database_override)
    assert stored.status == "discarded"


def test_fraud_analyzer_request_is_sent_with_transaction_fields(client: TestClient):
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["path"] = request.url.path
        sent["body"] = json.loads(request.content)
        return verdict("approved")(request)

    answer_with(handler)
    client.post("/transactions", json=PAYLOAD)

    assert sent["path"] == "/analyses"
    assert sent["body"] == {
        "transaction_id": sent["body"]["transaction_id"],
        "customer_id": PAYLOAD["customer_id"],
        "amount": 42,
        "origin": "app",
    }


def timeout(request):
    raise httpx.ReadTimeout("timed out", request=request)


def server_error(request):
    return httpx.Response(503, json={"detail": "down"})


def invalid_body(request):
    return httpx.Response(200, json={"transaction_id": 1, "status": "maybe"})


def wrong_transaction(request):
    return httpx.Response(200, json={"transaction_id": 999, "status": "approved"})


@pytest.mark.parametrize(
    "handler", [timeout, server_error, invalid_body, wrong_transaction]
)
def test_analyzer_failure_keeps_in_progress_and_returns_201(
    client: TestClient, get_database_override, handler, caplog
):
    answer_with(handler)

    with caplog.at_level(logging.WARNING):
        response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["status"] == "in_progress"
    stored = transaction_by_id(response.json()["id"], get_database_override)
    assert stored.status == "in_progress"
    assert "Fraud analysis failed for transaction" in caplog.text
    assert "%s" not in caplog.text
