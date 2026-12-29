from pathlib import Path

from sample import SAMPLE_BODY, request_schema, response_schema

from contract_testing import request_problems, response_problems

# The document is passed in, so no provider folder is needed here.
PROVIDER = Path("/nonexistent-provider")


def check_response(document, consumer, **kwargs):
    return response_problems(
        PROVIDER, "post", "/orders", consumer, document=document, **kwargs
    )


def check_request(document, body):
    return request_problems(PROVIDER, "post", "/orders", body, document=document)


def test_compatible_response_has_no_problems(document, consumer_response):
    assert check_response(document, consumer_response) == []


def test_compatible_request_has_no_problems(document):
    assert check_request(document, SAMPLE_BODY) == []


# Positive: changes the consumer can live with.


def test_extra_response_field_is_fine(document, consumer_response):
    response_schema(document)["properties"]["score"] = {"type": "number"}

    assert check_response(document, consumer_response) == []


def test_request_field_no_longer_required_is_fine(document):
    request_schema(document)["required"].remove("sku")

    assert check_request(document, {"order_id": 7}) == []


# Negative: responses.


def test_detects_removed_status(document, consumer_response):
    del response_schema(document)["properties"]["state"]
    response_schema(document)["required"].remove("state")

    assert any("missing" in p for p in check_response(document, consumer_response))


def test_detects_renamed_status(document, consumer_response):
    props = response_schema(document)["properties"]
    props["status"] = props.pop("state")
    response_schema(document)["required"] = ["order_id", "status"]

    assert any(
        "'state' is missing" in p for p in check_response(document, consumer_response)
    )


def test_detects_optional_status(document, consumer_response):
    response_schema(document)["required"].remove("state")

    assert any("optional" in p for p in check_response(document, consumer_response))


def test_detects_changed_type(document, consumer_response):
    response_schema(document)["properties"]["order_id"]["type"] = "string"

    assert any("type" in p for p in check_response(document, consumer_response))


def test_detects_new_enum_value(document, consumer_response):
    response_schema(document)["properties"]["state"]["enum"].append("pending")

    problems = check_response(document, consumer_response)
    assert any("pending" in p for p in problems)


def test_detects_anyof_nullable_field(document, consumer_response):
    response_schema(document)["properties"]["order_id"] = {
        "anyOf": [{"type": "integer"}, {"type": "null"}],
        "title": "Order Id",
    }

    problems = check_response(document, consumer_response)
    assert any("unsupported" in p for p in problems)


def test_detects_nullable_type_list(document, consumer_response):
    response_schema(document)["properties"]["order_id"]["type"] = ["integer", "null"]

    assert check_response(document, consumer_response)


def test_detects_format_change(document, consumer_response):
    response_schema(document)["properties"]["order_id"]["format"] = "int64"

    assert any("format" in p for p in check_response(document, consumer_response))


def test_detects_removed_route_for_response(document, consumer_response):
    del document["paths"]["/orders"]

    problems = check_response(document, consumer_response)
    assert problems == ["POST /orders is not in the provider's API"]


def test_detects_wrong_method_for_response(document, consumer_response):
    document["paths"]["/orders"]["put"] = document["paths"]["/orders"].pop("post")

    assert check_response(document, consumer_response)


def test_detects_missing_success_response(document, consumer_response):
    del document["paths"]["/orders"]["post"]["responses"]["200"]

    assert check_response(document, consumer_response)


def test_consumer_additional_properties_is_a_problem(document, consumer_response):
    consumer_response["additionalProperties"] = False

    assert check_response(document, consumer_response)


# Negative: requests.


def test_detects_new_required_request_field(document):
    request_schema(document)["properties"]["channel"] = {"type": "string"}
    request_schema(document)["required"].append("channel")

    problems = check_request(document, SAMPLE_BODY)
    assert any("channel" in p for p in problems)


def test_detects_changed_request_type(document):
    request_schema(document)["properties"]["order_id"]["type"] = "string"

    assert check_request(document, SAMPLE_BODY)


def test_detects_removed_request_route(document):
    del document["paths"]["/orders"]

    assert check_request(document, SAMPLE_BODY) == [
        "POST /orders is not in the provider's API"
    ]
