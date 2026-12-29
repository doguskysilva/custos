from copy import deepcopy
from pathlib import Path

from sample import ASYNC_SAMPLE, CONSUMER_MESSAGE, payload_schema

from contract_testing import message_problems
from contract_testing.checks import resolve

PROVIDER = Path("/nonexistent-provider")


def check(document, consumer=CONSUMER_MESSAGE, channel="order.placed"):
    return message_problems(PROVIDER, channel, consumer, document=document)


def doc():
    return deepcopy(ASYNC_SAMPLE)


def test_compatible_message_has_no_problems():
    assert check(doc()) == []


def test_extra_payload_field_is_fine():
    document = doc()
    payload_schema(document)["properties"]["note"] = {"type": "string"}

    assert check(document) == []


def test_detects_removed_field():
    document = doc()
    del payload_schema(document)["properties"]["state"]
    payload_schema(document)["required"].remove("state")

    assert any("'state' is missing" in p for p in check(document))


def test_detects_optional_field():
    document = doc()
    payload_schema(document)["required"].remove("state")

    assert any("optional" in p for p in check(document))


def test_detects_changed_type():
    document = doc()
    payload_schema(document)["properties"]["order_id"]["type"] = "string"

    assert check(document)


def test_detects_new_enum_value():
    document = doc()
    payload_schema(document)["properties"]["state"]["enum"].append("cancelled")

    assert any("cancelled" in p for p in check(document))


def test_detects_format_change():
    document = doc()
    payload_schema(document)["properties"]["order_id"]["format"] = "int64"

    assert any("format" in p for p in check(document))


def test_detects_unsupported_construct():
    document = doc()
    payload_schema(document)["properties"]["order_id"] = {
        "anyOf": [{"type": "integer"}, {"type": "null"}]
    }

    assert any("unsupported" in p for p in check(document))


def test_detects_missing_channel():
    assert check(doc(), channel="order.cancelled") == [
        "channel 'order.cancelled' is not in the provider's AsyncAPI"
    ]


def test_detects_channel_with_two_messages():
    document = doc()
    channel = document["channels"]["order.placed"]
    channel["messages"]["Other"] = deepcopy(channel["messages"]["Message"])

    assert any("exactly one message" in p for p in check(document))


def test_detects_message_without_payload():
    document = doc()
    del document["components"]["messages"]["order.placed:Message"]["payload"]

    assert any("no payload" in p for p in check(document))


def test_unresolvable_reference_is_a_problem():
    document = doc()
    document["components"]["messages"]["order.placed:Message"]["payload"] = {
        "$ref": "#/components/schemas/Missing"
    }

    assert any("cannot resolve" in p for p in check(document))


def test_resolve_follows_nested_references():
    document = doc()

    resolved = resolve({"$ref": "#/components/messages/order.placed:Message"}, document)

    assert resolved["payload"]["properties"]["state"]["enum"] == ["open", "closed"]
