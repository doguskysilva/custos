from datetime import UTC, datetime
from logging import Logger
from uuid import uuid4

from sqlmodel import Session

from src import repository
from src.components.events import FINAL_STATUSES
from src.components.fraud_analyzer import FraudAnalysisError, FraudAnalyzerClient
from src.wire import (
    FraudAnalysisRequest,
    NotificationType,
    TransactionEvent,
    TransactionIn,
    TransactionOut,
)


def create_transaction(
    transaction: TransactionIn,
    db: Session,
    logger: Logger,
    fraud_client: FraudAnalyzerClient,
) -> TransactionOut:
    # do anything with this transaction, like some validation
    logger.info("Saving transaction in database", transaction)
    saved = repository.store_transaction(transaction, db)

    try:
        answer = fraud_client.analyze(
            FraudAnalysisRequest(
                transaction_id=saved.id,
                customer_id=saved.customer_id,
                amount=saved.amount,
                origin=saved.origin,
            )
        )
    except FraudAnalysisError as exc:
        logger.warning(
            "Fraud analysis failed for transaction %s, keeping status in_progress: %s",
            saved.id,
            exc,
        )
        return saved

    return repository.update_status(saved.id, answer.status, db)


def transaction_event(
    transaction: TransactionOut, notification_type: NotificationType
) -> TransactionEvent | None:
    """The event for a final transaction, or None while it is in_progress."""
    if transaction.status not in FINAL_STATUSES:
        return None
    return TransactionEvent(
        event_id=uuid4(),
        occurred_at=datetime.now(UTC),
        transaction_id=transaction.id,
        customer_id=transaction.customer_id,
        amount=transaction.amount,
        status=transaction.status,
        notification_type=notification_type,
    )
