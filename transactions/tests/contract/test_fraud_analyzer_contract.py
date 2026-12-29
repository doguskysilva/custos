"""Consumer contract: what transactions sends to and reads from fraud-analyzer.

fraud-analyzer's OpenAPI document is generated at test time, so the contract
always follows the provider's current code. Nothing is committed.
"""

import json
import os
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path

import httpx
import pytest

from src.components.fraud_analyzer import FraudAnalysisError
from src.wire import FraudAnalysisRequest, FraudAnalysisResponse
from tests.contract.openapi_check import request_problems, response_problems
from tests.fakes import fraud_client_for

PROVIDER_DIR = Path(__file__).resolve().parents[3] / "fraud-analyzer"
# Variables from this project's venv must not leak into the provider's uv run.
LEAKED_VARIABLES = {"VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"}
GENERATE = "import json; from src.main import app; print(json.dumps(app.openapi()))"

REQUEST = FraudAnalysisRequest(
    transaction_id=7,
    customer_id="a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    amount=42,
    origin="app",
)


@pytest.fixture(scope="session")
def provider_openapi() -> dict:
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("uv is needed to generate fraud-analyzer's OpenAPI document")

    env = {k: v for k, v in os.environ.items() if k not in LEAKED_VARIABLES}
    result = subprocess.run(
        [uv, "run", "--locked", "python", "-c", GENERATE],
        cwd=PROVIDER_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"could not generate fraud-analyzer's OpenAPI:\n{result.stderr}")
    return json.loads(result.stdout)


@pytest.fixture(scope="session")
def consumer_response_schema() -> dict:
    return FraudAnalysisResponse.model_json_schema()


def answering(status: str, **extra):
    def handler(request: httpx.Request) -> httpx.Response:
        body = {
            "transaction_id": json.loads(request.content)["transaction_id"],
            "status": status,
            **extra,
        }
        return httpx.Response(200, json=body)

    return handler


def test_request_sent_by_client_is_accepted_by_provider(provider_openapi):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return answering("approved")(request)

    fraud_client_for(handler).analyze(REQUEST)

    assert request_problems(captured["body"], provider_openapi) == []


def test_provider_response_is_compatible_with_consumer(
    provider_openapi, consumer_response_schema
):
    assert response_problems(consumer_response_schema, provider_openapi) == []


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


# Negative and positive tests on mutated copies of the provider document.


def mutated(openapi: dict, change) -> dict:
    document = deepcopy(openapi)
    change(document)
    return document


def response_props(document: dict) -> dict:
    return document["components"]["schemas"]["AnalysisResponse"]


def request_props(document: dict) -> dict:
    return document["components"]["schemas"]["AnalysisRequest"]


def test_detects_removed_status(provider_openapi, consumer_response_schema):
    def change(doc):
        del response_props(doc)["properties"]["status"]
        response_props(doc)["required"].remove("status")

    assert response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )


def test_detects_renamed_status(provider_openapi, consumer_response_schema):
    def change(doc):
        props = response_props(doc)["properties"]
        props["state"] = props.pop("status")
        response_props(doc)["required"] = ["transaction_id", "state"]

    assert response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )


def test_detects_optional_status(provider_openapi, consumer_response_schema):
    def change(doc):
        response_props(doc)["required"].remove("status")

    problems = response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )
    assert any("optional" in p for p in problems)


def test_detects_changed_type(provider_openapi, consumer_response_schema):
    def change(doc):
        response_props(doc)["properties"]["transaction_id"]["type"] = "string"

    assert response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )


def test_detects_nullable_field(provider_openapi, consumer_response_schema):
    def change(doc):
        response_props(doc)["properties"]["transaction_id"] = {
            "anyOf": [{"type": "integer"}, {"type": "null"}],
            "title": "Transaction Id",
        }

    problems = response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )
    assert any("unsupported" in p for p in problems)


def test_detects_nullable_type_list(provider_openapi, consumer_response_schema):
    def change(doc):
        response_props(doc)["properties"]["transaction_id"]["type"] = [
            "integer",
            "null",
        ]

    assert response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )


def test_detects_new_status_value(provider_openapi, consumer_response_schema):
    def change(doc):
        status = response_props(doc)["properties"]["status"]
        status["enum"].append("pending")

    problems = response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )
    assert any("pending" in p for p in problems)


def test_detects_removed_route(provider_openapi, consumer_response_schema):
    def change(doc):
        del doc["paths"]["/analyses"]

    assert response_problems(
        consumer_response_schema, mutated(provider_openapi, change)
    )


def test_detects_new_required_request_field(provider_openapi):
    def change(doc):
        request_props(doc)["properties"]["channel"] = {"type": "string"}
        request_props(doc)["required"].append("channel")

    problems = request_problems(
        json.loads(REQUEST.model_dump_json()), mutated(provider_openapi, change)
    )
    assert any("channel" in p for p in problems)


def test_detects_changed_request_type(provider_openapi):
    def change(doc):
        request_props(doc)["properties"]["amount"]["type"] = "string"

    assert request_problems(
        json.loads(REQUEST.model_dump_json()), mutated(provider_openapi, change)
    )


def test_detects_removed_request_route(provider_openapi):
    def change(doc):
        del doc["paths"]["/analyses"]

    assert request_problems(
        json.loads(REQUEST.model_dump_json()), mutated(provider_openapi, change)
    )


def test_accepts_extra_response_field(provider_openapi, consumer_response_schema):
    def change(doc):
        response_props(doc)["properties"]["score"] = {"type": "number"}

    assert (
        response_problems(consumer_response_schema, mutated(provider_openapi, change))
        == []
    )


def test_accepts_request_field_no_longer_required(provider_openapi):
    def change(doc):
        request_props(doc)["required"].remove("amount")

    assert (
        request_problems(
            json.loads(REQUEST.model_dump_json()), mutated(provider_openapi, change)
        )
        == []
    )
