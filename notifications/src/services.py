from logging import Logger

from src.components.seen_events import SeenEvents
from src.wire import TransactionEvent


def handle_transaction_event(
    event: TransactionEvent, seen: SeenEvents, logger: Logger
) -> bool:
    """Log the notification that would be sent. Send nothing.

    Return False when the event was already handled.
    """
    if not seen.add(event.event_id):
        logger.info("Ignoring duplicate event %s", event.event_id)
        return False

    logger.info(
        "Would send a %s notification for transaction %s (%s)",
        event.notification_type,
        event.transaction_id,
        event.status,
    )
    return True
