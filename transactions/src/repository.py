from typing import Optional

from sqlmodel import Session

from src.models import Transaction
from src.wire import TransactionIn, TransactionOut


def store_transaction(transaction: TransactionIn, db: Session) -> TransactionOut:
    db_transaction = Transaction(
        **transaction.model_dump(exclude={"notification_type"})
    )

    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)

    return TransactionOut.model_validate(db_transaction)


def update_status(id: int, status: str, db: Session) -> TransactionOut:
    db_transaction = db.get(Transaction, id)
    db_transaction.status = status

    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)

    return TransactionOut.model_validate(db_transaction)


def transaction_by_id(id: int, db: Session) -> Optional[TransactionOut]:
    transaction = db.get(Transaction, id)

    if transaction is None:
        return None

    return TransactionOut.model_validate(transaction)
