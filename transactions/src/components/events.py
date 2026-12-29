import asyncio
from logging import Logger

from faststream.rabbit import (
    ExchangeType,
    RabbitExchange,
    RabbitPublisher,
    RabbitRouter,
)

from src.components.settings import Settings
from src.wire import TransactionEvent

EXCHANGE = RabbitExchange("transactions", type=ExchangeType.TOPIC, durable=True)
FINAL_STATUSES = ("approved", "discarded")


def add_publishers(
    router: RabbitRouter, settings: Settings
) -> dict[str, RabbitPublisher]:
    """One registered publisher per final status, so AsyncAPI lists them."""
    return {
        status: router.publisher(
            exchange=EXCHANGE,
            routing_key=f"transaction.{status}",
            # Persistent message. mandatory=False: with no queue bound, the
            # message is dropped instead of raising a delivery error.
            persist=True,
            mandatory=False,
            timeout=settings.publish_timeout,
            schema=TransactionEvent,
            title=f"transaction.{status}",
            description=f"A transaction was {status}.",
        )
        for status in FINAL_STATUSES
    }


async def publish_event(
    publisher: RabbitPublisher,
    event: TransactionEvent,
    logger: Logger,
    timeout: float,
) -> None:
    """Publish in the background. A failure or timeout is logged, never raised."""
    try:
        await asyncio.wait_for(
            publisher.publish(event.model_dump(mode="json")), timeout=timeout
        )
    except Exception as exc:
        logger.warning(
            "Could not publish event %s for transaction %s: %s",
            event.event_id,
            event.transaction_id,
            exc,
        )
