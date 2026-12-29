from faststream.rabbit import (
    ExchangeType,
    RabbitBroker,
    RabbitExchange,
    RabbitQueue,
)

# The producer's exchange. It must match the producer's declaration.
TRANSACTIONS_EXCHANGE = RabbitExchange(
    "transactions", type=ExchangeType.TOPIC, durable=True
)

# Messages this service rejects go here, so they are kept, not requeued forever.
DEAD_LETTER_EXCHANGE = RabbitExchange(
    "notifications.dlx", type=ExchangeType.FANOUT, durable=True
)
DEAD_LETTER_QUEUE = RabbitQueue("notifications.transactions.dlq", durable=True)

TRANSACTIONS_QUEUE = RabbitQueue(
    "notifications.transactions",
    durable=True,
    routing_key="transaction.*",
    arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE.name},
)


async def declare_dead_letters(broker: RabbitBroker) -> None:
    """Declare the dead-letter exchange and queue, and bind the queue.

    The queue is not consumed, so dead letters stay there to be inspected.
    """
    exchange = await broker.declare_exchange(DEAD_LETTER_EXCHANGE)
    queue = await broker.declare_queue(DEAD_LETTER_QUEUE)
    await queue.bind(exchange)
