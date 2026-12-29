from fastapi.testclient import TestClient


def test_get_root(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"service": "fraud-analizer"}


def test_get_version(client: TestClient):
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json() == {"service": "fraud-analizer", "version": "0.0.1"}
