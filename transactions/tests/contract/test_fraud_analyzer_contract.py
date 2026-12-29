"""Consumer contract: what transactions sends to and reads from fraud-analyzer.

fraud-analyzer's OpenAPI document is generated at test time from its code by
the shared contract_testing library, so nothing is committed.
"""

import json
from pathlib import Path

import httpx
import pytest
from contract_testing import request_problems, response_problems

from src.components.fraud_analyzer import FraudAnalysisError
from src.wire import FraudAnalysisRequest, FraudAnalysisResponse
from tests.fakes import fraud_client_for

PROVIDER = Path(__file__).resolve().parents[3] / "fraud-analyzer"

REQUEST = FraudAnalysisRequest(
    transaction_id=7,
    customer_id="a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    amount=42,
    origin="app",
)


def answering(status: str, **extra):
    def handler(request: httpx.Request) -> httpx.Response:
        body = {
            "transaction_id": json.loads(request.content)["transaction_id"],
            "status": status,
            **extra,
        }
        return httpx.Response(200, json=body)

    return handler


def test_request_sent_by_client_is_accepted_by_provider():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return answering("approved")(request)

    fraud_client_for(handler).analyze(REQUEST)

    assert request_problems(PROVIDER, "post", "/analyses", captured["body"]) == []


def test_provider_response_is_compatible_with_consumer():
    consumer = FraudAnalysisResponse.model_json_schema()

    assert response_problems(PROVIDER, "post", "/analyses", consumer) == []


def test_client_parses_approved_and_discarded_responses():
    for status in ("approved", "discarded"):
        answer = fraud_client_for(answering(status)).analyze(REQUEST)

        assert answer == FraudAnalysisResponse(transaction_id=7, status=status)


def test_client_accepts_extra_fields_in_response():
    answer = fraud_client_for(answering("approved", score=0.2)).analyze(REQUEST)

    assert answer.status == "approved"


def test_client_rejects_unknown_status():
    with pytest.raises(FraudAnalysisError):
        fraud_client_for(answering("pending")).analyze(REQUEST)
