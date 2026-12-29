"""Consumer contract: what transactions sends to and reads from fraud-analyzer."""

import json
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker

from src.wire import FraudAnalysisRequest, FraudAnalysisResponse
from tests.fakes import fraud_client_for

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts" / "fraud-analyzer"


def load_schema(name: str) -> dict:
    return json.loads((CONTRACTS / name).read_text())


def validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


REQUEST_SCHEMA = load_schema("analysis-request.schema.json")
RESPONSE_SCHEMA = load_schema("analysis-response.schema.json")

REQUEST = FraudAnalysisRequest(
    transaction_id=7,
    customer_id="a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    amount=42,
    origin="app",
)


def answering(status: str):
    def handler(request: httpx.Request) -> httpx.Response:
        body = {
            "transaction_id": json.loads(request.content)["transaction_id"],
            "status": status,
        }
        return httpx.Response(200, json=body)

    return handler


def test_request_sent_by_client_matches_schema():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return answering("approved")(request)

    fraud_client_for(handler).analyze(REQUEST)

    validator(REQUEST_SCHEMA).validate(captured["body"])


def test_request_schema_rejects_invalid_uuid():
    # Guards the format checker: without it, uuid would not be enforced.
    bad = {**json.loads(REQUEST.model_dump_json()), "customer_id": "not-a-uuid"}

    assert not validator(REQUEST_SCHEMA).is_valid(bad)


def test_client_parses_approved_and_discarded_responses():
    for status in ("approved", "discarded"):
        client = fraud_client_for(answering(status))

        answer = client.analyze(REQUEST)

        assert answer == FraudAnalysisResponse(transaction_id=7, status=status)
        validator(RESPONSE_SCHEMA).validate(answer.model_dump(mode="json"))


def test_wire_field_names_match_schema_properties():
    assert set(FraudAnalysisRequest.model_fields) == set(REQUEST_SCHEMA["properties"])
    assert set(FraudAnalysisResponse.model_fields) == set(RESPONSE_SCHEMA["properties"])
