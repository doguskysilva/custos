import logging
import uuid
from functools import partial

import pytest
from fastapi.exceptions import RequestValidationError

from src.components.broker import TRANSACTIONS_EXCHANGE
from src.components.seen_events import SeenEvents
from src.main import broker, seen_events

EVENT = {
    "event_id": "5c6af064-3cc1-4386-b3ea-50cec76b50a1",
    "occurred_at": "2026-12-29T04:16:56.796733Z",
    "transaction_id": 1,
    "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
    "amount": 42,
    "status": "approved",
    "notification_type": "push",
}


def publish(portal, routing_key: str, body):
    send = partial(
        broker.publish,
        body,
        exchange=TRANSACTIONS_EXCHANGE,
        routing_key=routing_key,
    )
    portal.call(send)


@pytest.fixture(autouse=True)
def fresh_seen_events():
    seen_events._ids.clear()


@pytest.mark.parametrize(
    "routing_key, status",
    [("transaction.approved", "approved"), ("transaction.discarded", "discarded")],
)
def test_each_channel_logs_the_notification(
    in_memory_broker, caplog, routing_key, status
):
    portal = in_memory_broker
    body = {**EVENT, "event_id": str(uuid.uuid4()), "status": status}

    with caplog.at_level(logging.INFO, logger="notifications"):
        publish(portal, routing_key, body)

    assert f"Would send a push notification for transaction 1 ({status})" in caplog.text


@pytest.mark.parametrize("notification_type", ["email", "push", "sms"])
def test_each_notification_type_is_logged(in_memory_broker, caplog, notification_type):
    body = {
        **EVENT,
        "event_id": str(uuid.uuid4()),
        "notification_type": notification_type,
    }

    with caplog.at_level(logging.INFO, logger="notifications"):
        publish(in_memory_broker, "transaction.approved", body)

    assert f"Would send a {notification_type} notification" in caplog.text


def test_extra_fields_are_ignored(in_memory_broker, caplog):
    body = {**EVENT, "event_id": str(uuid.uuid4()), "channel_hint": "x", "amount": 9}

    with caplog.at_level(logging.INFO, logger="notifications"):
        publish(in_memory_broker, "transaction.approved", body)

    assert "Would send a push notification for transaction 1" in caplog.text


def test_duplicate_event_is_ignored(in_memory_broker, caplog):
    body = {**EVENT, "event_id": str(uuid.uuid4())}

    with caplog.at_level(logging.INFO, logger="notifications"):
        publish(in_memory_broker, "transaction.approved", body)
        publish(in_memory_broker, "transaction.approved", body)

    assert caplog.text.count("Would send") == 1
    assert "Ignoring duplicate event" in caplog.text


def test_seen_events_is_bounded():
    seen = SeenEvents(limit=2)
    first, second, third = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    assert seen.add(first) and seen.add(second) and seen.add(third)
    # The oldest id was forgotten, so it counts as new again.
    assert seen.add(first)
    assert not seen.add(third)


def test_invalid_status_is_not_handled(in_memory_broker, caplog):
    body = {**EVENT, "event_id": str(uuid.uuid4()), "status": "pending"}

    with caplog.at_level(logging.INFO, logger="notifications"):
        with pytest.raises(RequestValidationError):
            publish(in_memory_broker, "transaction.approved", body)

    assert "Would send" not in caplog.text


def test_missing_required_field_is_not_handled(in_memory_broker, caplog):
    body = {k: v for k, v in EVENT.items() if k != "transaction_id"}
    body["event_id"] = str(uuid.uuid4())

    with caplog.at_level(logging.INFO, logger="notifications"):
        with pytest.raises(RequestValidationError):
            publish(in_memory_broker, "transaction.approved", body)

    assert "Would send" not in caplog.text


def test_unparseable_body_is_not_handled(in_memory_broker, caplog):
    with caplog.at_level(logging.INFO, logger="notifications"):
        with pytest.raises(RequestValidationError):
            publish(in_memory_broker, "transaction.approved", "not json {")

    assert "Would send" not in caplog.text
