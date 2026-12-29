from pathlib import Path

from fastapi.testclient import TestClient

from src.dependencies import get_settings
from src.main import app


def test_startup_creates_database(tmp_path: Path, monkeypatch):
    database = tmp_path / "resources" / "transactions.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")
    monkeypatch.setattr(app, "dependency_overrides", {})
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
