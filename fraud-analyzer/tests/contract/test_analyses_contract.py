"""Provider contract: what fraud-analyzer accepts and returns on POST /analyses."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from src.wire import AnalysisRequest, AnalysisResponse

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts" / "fraud-analyzer"


def load_schema(name: str) -> dict:
    return json.loads((CONTRACTS / name).read_text())


def validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


REQUEST_SCHEMA = load_schema("analysis-request.schema.json")
RESPONSE_SCHEMA = load_schema("analysis-response.schema.json")

VALID_REQUEST = {
    "transaction_id": 7,
    "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    "amount": 42,
    "origin": "app",
}


def test_schema_valid_request_is_accepted(client: TestClient):
    validator(REQUEST_SCHEMA).validate(VALID_REQUEST)

    response = client.post("/analyses", json=VALID_REQUEST)

    assert response.status_code == 200


def test_responses_for_both_outcomes_match_schema(client: TestClient):
    outcomes = set()
    for amount in (42, 10001):
        body = client.post("/analyses", json={**VALID_REQUEST, "amount": amount}).json()
        validator(RESPONSE_SCHEMA).validate(body)
        outcomes.add(body["status"])

    assert outcomes == {"approved", "discarded"}


def test_missing_field_is_rejected(client: TestClient):
    body = {k: v for k, v in VALID_REQUEST.items() if k != "origin"}

    assert not validator(REQUEST_SCHEMA).is_valid(body)
    assert client.post("/analyses", json=body).status_code == 422


def test_extra_field_is_rejected(client: TestClient):
    body = {**VALID_REQUEST, "extra": True}

    assert not validator(REQUEST_SCHEMA).is_valid(body)
    assert client.post("/analyses", json=body).status_code == 422


def test_invalid_uuid_is_rejected(client: TestClient):
    body = {**VALID_REQUEST, "customer_id": "not-a-uuid"}

    assert not validator(REQUEST_SCHEMA).is_valid(body)
    assert client.post("/analyses", json=body).status_code == 422


def test_wire_field_names_match_schema_properties():
    assert set(AnalysisRequest.model_fields) == set(REQUEST_SCHEMA["properties"])
    assert set(AnalysisResponse.model_fields) == set(RESPONSE_SCHEMA["properties"])
