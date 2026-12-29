import pytest
from anyio.from_thread import start_blocking_portal
from fastapi.testclient import TestClient
from faststream.rabbit import TestRabbitBroker

from src.main import api, broker


@pytest.fixture
def client():
    return TestClient(api)


@pytest.fixture
def in_memory_broker():
    """Run the consumer against FastStream's in-memory RabbitMQ broker."""
    with start_blocking_portal() as portal:
        test_broker = TestRabbitBroker(broker)
        portal.call(test_broker.__aenter__)
        try:
            yield portal
        finally:
            portal.call(test_broker.__aexit__, None, None, None)
