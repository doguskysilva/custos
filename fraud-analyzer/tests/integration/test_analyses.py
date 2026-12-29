import pytest
from fastapi.testclient import TestClient

from src.dependencies import get_settings

PAYLOAD = {
    "transaction_id": 1,
    "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    "amount": 42,
    "origin": "app",
}


def with_amount(amount: int) -> dict:
    return {**PAYLOAD, "amount": amount}


@pytest.mark.parametrize(
    "amount, status",
    [(10000, "approved"), (10001, "discarded"), (1, "approved")],
)
def test_default_limit_is_10000(client: TestClient, amount: int, status: str):
    response = client.post("/analyses", json=with_amount(amount))

    assert response.status_code == 200
    assert response.json() == {"transaction_id": 1, "status": status}


def test_limit_is_configured_by_environment(client: TestClient, monkeypatch):
    monkeypatch.setenv("AMOUNT_LIMIT", "500")
    get_settings.cache_clear()
    try:
        assert (
            client.post("/analyses", json=with_amount(500)).json()["status"]
            == "approved"
        )
        assert (
            client.post("/analyses", json=with_amount(501)).json()["status"]
            == "discarded"
        )
    finally:
        get_settings.cache_clear()


def test_response_echoes_transaction_id(client: TestClient):
    response = client.post("/analyses", json={**PAYLOAD, "transaction_id": 77})

    assert response.json()["transaction_id"] == 77


def test_analysis_is_repeatable(client: TestClient):
    # Pure query: the same request gives the same answer every time.
    first = client.post("/analyses", json=PAYLOAD).json()
    second = client.post("/analyses", json=PAYLOAD).json()

    assert first == second


def test_extra_fields_are_accepted(client: TestClient):
    response = client.post(
        "/analyses",
        json={**PAYLOAD, "channel": "mobile", "origin": "web"},
    )

    assert response.status_code == 200
    assert response.json() == {"transaction_id": 1, "status": "approved"}


def test_missing_required_field_is_rejected(client: TestClient):
    body = {k: v for k, v in PAYLOAD.items() if k != "amount"}

    assert client.post("/analyses", json=body).status_code == 422
