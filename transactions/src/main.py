import asyncio
from contextlib import asynccontextmanager
from logging import Logger

from fastapi import BackgroundTasks, Depends, FastAPI, status
from faststream.rabbit.fastapi import RabbitRouter
from sqlmodel import Session

from src import dependencies, services, wire
from src.components.database import init_database
from src.components.events import add_publishers, publish_event
from src.components.fraud_analyzer import FraudAnalyzerClient

settings = dependencies.get_settings()
# fail_fast=False and no schema route: the AsyncAPI document comes from code.
broker = RabbitRouter(settings.rabbitmq_url, fail_fast=False, schema_url=None)
publishers = add_publishers(broker, settings)


def _log_broker_start_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception() is not None:
        dependencies.get_logger().warning(
            "RabbitMQ broker did not start: %s", task.exception()
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database(dependencies.get_settings())

    # Connect in the background: start() waits for RabbitMQ, which must not
    # stop the service from starting or serving requests.
    connecting = asyncio.create_task(broker.broker.start())
    connecting.add_done_callback(_log_broker_start_failure)
    try:
        yield
    finally:
        connecting.cancel()
        await broker.broker.stop()


app = FastAPI(lifespan=lifespan)


@app.get("/")
def read_root():
    return {"service": "transactions"}


@app.get("/version")
def version():
    return {"service": "transactions", "version": "0.0.1"}


@app.post(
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
