import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitBroker
from faststream_fastapi import FastStreamAPI

from src import services
from src.components.broker import (
    TRANSACTIONS_EXCHANGE,
    TRANSACTIONS_QUEUE,
    declare_dead_letters,
)
from src.components.seen_events import SeenEvents
from src.components.settings import Settings
from src.wire import TransactionEvent

# INFO is needed for the "Would send" lines to reach the container logs.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger("notifications")

settings = Settings()
# fail_fast=False: a missing RabbitMQ must not fail the connection attempt.
broker = RabbitBroker(settings.rabbitmq_url, fail_fast=False)
seen_events = SeenEvents(settings.seen_events_limit)

_connecting: list[asyncio.Task] = []


def _log_start_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception() is not None:
        logger.warning("RabbitMQ broker did not start: %s", task.exception())


async def _connect_and_start(rabbit: RabbitBroker) -> None:
    # Dead letters are declared before the subscriber starts consuming.
    await rabbit.connect()
    await declare_dead_letters(rabbit)
    await rabbit.start()


async def _start_in_background(rabbit: RabbitBroker) -> None:
    """Start the broker without waiting: start() blocks while RabbitMQ is down."""
    task = asyncio.create_task(_connect_and_start(rabbit))
    task.add_done_callback(_log_start_failure)
    _connecting.append(task)


@broker.subscriber(
    TRANSACTIONS_QUEUE,
    TRANSACTIONS_EXCHANGE,
    # A message that fails to parse or handle is rejected, which dead-letters it.
    ack_policy=AckPolicy.REJECT_ON_ERROR,
)
def on_transaction_event(event: TransactionEvent) -> None:
    services.handle_transaction_event(event, seen_events, logger)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        for task in _connecting:
            task.cancel()
        _connecting.clear()


# The FastAPI application. Routes live here.
api = FastAPI(lifespan=lifespan)


@api.get("/")
def read_root():
    return {"service": "notifications"}


@api.get("/version")
def version():
    return {"service": "notifications", "version": "0.0.1"}


# What uvicorn serves. asyncapi_path=None adds no AsyncAPI HTTP routes.
app = FastStreamAPI(
    broker,
    application=api,
    asyncapi_path=None,
    connection_hook=_start_in_background,
)
