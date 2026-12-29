import asyncio
from contextlib import asynccontextmanager
from logging import Logger

from fastapi import BackgroundTasks, Depends, FastAPI, status
from faststream.rabbit import RabbitBroker
from faststream_fastapi import FastStreamAPI
from sqlmodel import Session

from src import dependencies, services, wire
from src.components.database import init_database
from src.components.events import add_publishers, publish_event
from src.components.fraud_analyzer import FraudAnalyzerClient

settings = dependencies.get_settings()
# fail_fast=False: a missing RabbitMQ must not fail the connection attempt.
broker = RabbitBroker(settings.rabbitmq_url, fail_fast=False)
publishers = add_publishers(broker, settings)

_connecting: list[asyncio.Task] = []


def _log_start_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception() is not None:
        dependencies.get_logger().warning(
            "RabbitMQ broker did not start: %s", task.exception()
        )


async def _start_in_background(rabbit: RabbitBroker) -> None:
    """Start the broker without waiting: start() blocks while RabbitMQ is down."""
    task = asyncio.create_task(rabbit.start())
    task.add_done_callback(_log_start_failure)
    _connecting.append(task)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database(dependencies.get_settings())
    try:
        yield
    finally:
        for task in _connecting:
            task.cancel()
        _connecting.clear()


# The FastAPI application. Routes and dependency overrides live here.
api = FastAPI(lifespan=lifespan)

# What uvicorn serves. It runs the lifespan above, then connects the broker.
# asyncapi_path=None: no AsyncAPI HTTP routes are added to the app.
app = FastStreamAPI(
    broker,
    application=api,
    asyncapi_path=None,
    connection_hook=_start_in_background,
)


@api.get("/")
def read_root():
    return {"service": "transactions"}


@api.get("/version")
def version():
    return {"service": "transactions", "version": "0.0.1"}


@api.post(
    "/transactions",
    status_code=status.HTTP_201_CREATED,
    response_model=wire.TransactionOut,
)
def create_transaction(
    transaction: wire.TransactionIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(dependencies.get_database),
    logger: Logger = Depends(dependencies.get_logger),
    fraud_client: FraudAnalyzerClient = Depends(dependencies.get_fraud_client),
):
    saved = services.create_transaction(transaction, db, logger, fraud_client)

    # Published after the response is sent. Nothing is published while in_progress.
    event = services.transaction_event(saved, transaction.notification_type)
    if event is not None:
        background_tasks.add_task(
            publish_event,
            publishers[saved.status],
            event,
            logger,
            settings.publish_timeout,
        )

    return saved
