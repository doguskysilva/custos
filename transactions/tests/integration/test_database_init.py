from pathlib import Path

from fastapi.testclient import TestClient

from src.dependencies import get_fraud_client, get_settings
from src.main import api, app
from tests.fakes import fraud_client_for, unreachable


def test_startup_creates_database(tmp_path: Path, monkeypatch, in_memory_broker):
    database = tmp_path / "resources" / "transactions.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")
    monkeypatch.setattr(api, "dependency_overrides", {})
    api.dependency_overrides[get_fraud_client] = lambda: fraud_client_for(unreachable)
    get_settings.cache_clear()

    payload = {
        "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
        "amount": 42,
        "origin": "app",
    }

    try:
        with TestClient(app) as client:
            response = client.post("/transactions", json=payload)
    finally:
        get_settings.cache_clear()

    assert response.status_code == 201
    assert database.exists()
