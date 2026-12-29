import pytest
from fastapi.testclient import TestClient

PAYLOAD = {"customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae", "amount": 42}


@pytest.mark.parametrize("origin", ["app", "web", "internal"])
def test_known_origin_is_accepted(client: TestClient, origin: str):
    response = client.post("/transactions", json={**PAYLOAD, "origin": origin})

    assert response.status_code == 201
    assert response.json()["origin"] == origin


@pytest.mark.parametrize("extra", [{}, {"origin": "fax"}, {"origin": None}])
def test_missing_or_unknown_origin_is_rejected(client: TestClient, extra: dict):
    response = client.post("/transactions", json={**PAYLOAD, **extra})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "origin"]
