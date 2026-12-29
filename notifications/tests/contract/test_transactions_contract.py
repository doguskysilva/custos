"""Consumer contract: the transaction events this service reads."""

from fnmatch import fnmatch
from pathlib import Path

import pytest
from contract_testing import message_problems

from src.components.broker import TRANSACTIONS_QUEUE
from src.wire import TransactionEvent

PROVIDER = Path(__file__).resolve().parents[3] / "transactions"
CHANNELS = ["transaction.approved", "transaction.discarded"]
CONSUMER = TransactionEvent.model_json_schema()


@pytest.mark.parametrize("channel", CHANNELS)
def test_transactions_publishes_what_this_service_reads(channel):
    assert message_problems(PROVIDER, channel, CONSUMER) == []


def test_queue_binding_matches_every_channel():
    binding = TRANSACTIONS_QUEUE.routing_key

    assert all(fnmatch(channel, binding) for channel in CHANNELS)
