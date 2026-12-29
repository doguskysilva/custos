from logging import Logger

from sqlmodel import Session

from src import repository
from src.components.fraud_analyzer import FraudAnalysisError, FraudAnalyzerClient
from src.wire import FraudAnalysisRequest, TransactionIn, TransactionOut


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
