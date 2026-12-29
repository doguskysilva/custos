from typing import Optional

from sqlmodel import Session

from src.models import Transaction
from src.wire import TransactionIn


def store_transaction(transaction: TransactionIn, db: Session) -> Transaction:
    db_transaction = Transaction(**transaction.model_dump())

    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)

    return db_transaction


def transaction_by_id(id: int, db: Session) -> Optional[Transaction]:
    return db.get(Transaction, id)
