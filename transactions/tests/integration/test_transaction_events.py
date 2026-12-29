import json
import logging
from unittest import mock
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from src import dependencies
from src.main import app, publishers
from src.models import Transaction
from tests.fakes import fraud_client_for, unreachable

PAYLOAD = {
    "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    "amount": 42,
    "origin": "app",
}


def answer_with(status: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        transaction_id = json.loads(request.content)["transaction_id"]
        return httpx.Response(
            200, json={"transaction_id": transaction_id, "status": status}
        )

    app.dependency_overrides[dependencies.get_fraud_client] = lambda: fraud_client_for(
        handler
    )


def published(status: str) -> list[dict]:
    return [c.args[0] for c in publishers[status].mock.call_args_list]


@pytest.fixture(autouse=True)
def analyzer_down_by_default():
    app.dependency_overrides[dependencies.get_fraud_client] = lambda: fraud_client_for(
        unreachable
    )


def test_approved_is_published_to_approved_routing_key(
    client: TestClient, in_memory_broker
):
    answer_with("approved")

    response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    events = published("approved")
    assert len(events) == 1
    assert events[0]["status"] == "approved"
    assert events[0]["transaction_id"] == response.json()["id"]
    assert published("discarded") == []


def test_discarded_is_published_to_discarded_routing_key(
    client: TestClient, in_memory_broker
):
    answer_with("discarded")

    response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    events = published("discarded")
    assert len(events) == 1
    assert events[0]["status"] == "discarded"
    assert events[0]["transaction_id"] == response.json()["id"]
    assert published("approved") == []


def test_default_notification_type_is_push(client: TestClient, in_memory_broker):
    answer_with("approved")

    client.post("/transactions", json=PAYLOAD)

    assert published("approved")[0]["notification_type"] == "push"


@pytest.mark.parametrize("notification_type", ["email", "push", "sms"])
def test_explicit_notification_type_is_in_event(
    client: TestClient, in_memory_broker, notification_type
):
    answer_with("discarded")

    client.post(
        "/transactions", json={**PAYLOAD, "notification_type": notification_type}
    )

    assert published("discarded")[0]["notification_type"] == notification_type


def test_in_progress_publishes_nothing(client: TestClient, in_memory_broker):
    response = client.post(
        "/transactions", json={**PAYLOAD, "notification_type": "sms"}
    )

    assert response.json()["status"] == "in_progress"
    assert published("approved") == []
    assert published("discarded") == []


def test_invalid_notification_type_is_rejected(client: TestClient, in_memory_broker):
    response = client.post(
        "/transactions", json={**PAYLOAD, "notification_type": "fax"}
    )

    assert response.status_code == 422
    assert published("approved") == []
    assert published("discarded") == []


def test_event_has_the_documented_fields(client: TestClient, in_memory_broker):
    answer_with("approved")

    client.post("/transactions", json={**PAYLOAD, "notification_type": "email"})

    event = published("approved")[0]
    assert set(event) == {
        "event_id",
        "occurred_at",
        "transaction_id",
        "customer_id",
        "amount",
        "status",
        "notification_type",
    }
    assert UUID(event["event_id"]).version == 4
    assert event["occurred_at"].endswith("Z")
    assert event["customer_id"] == PAYLOAD["customer_id"]
    assert event["amount"] == PAYLOAD["amount"]


def test_notification_type_is_not_stored_nor_returned(
    client: TestClient, in_memory_broker
):
    answer_with("approved")

    response = client.post(
        "/transactions", json={**PAYLOAD, "notification_type": "sms"}
    )

    assert "notification_type" not in response.json()
    columns = set(Transaction.__table__.columns.keys())
    assert columns == {"id", "customer_id", "amount", "origin", "status"}


def test_broker_failure_does_not_affect_the_post(
    client: TestClient, in_memory_broker, caplog
):
    answer_with("approved")
    failing = mock.AsyncMock(side_effect=ConnectionError("broker is down"))

    with mock.patch.object(publishers["approved"], "publish", failing):
        with caplog.at_level(logging.WARNING):
            response = client.post("/transactions", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    assert "Could not publish event" in caplog.text
    assert "broker is down" in caplog.text
    assert "%s" not in caplog.text


def test_asyncapi_lists_both_published_events(in_memory_broker):
    from src.main import broker

    document = broker.schema.to_specification().to_jsonable()

    assert "transaction.approved" in str(document["channels"])
    assert "transaction.discarded" in str(document["channels"])
    assert "TransactionEvent" in str(document["components"]["schemas"])
