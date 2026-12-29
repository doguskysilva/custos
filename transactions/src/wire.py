from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from .models import Origin, TransactionBase

NotificationType = Literal["email", "push", "sms"]


class TransactionIn(TransactionBase):
    origin: Origin
    # Request only: not stored, so it is not a column and not in the response.
    notification_type: NotificationType = "push"


class TransactionOut(TransactionBase):
    id: int
    status: str


class FraudAnalysisRequest(BaseModel):
    """Body sent to fraud-analyzer POST /analyses."""

    transaction_id: int
    customer_id: UUID
    amount: int
    origin: str


class FraudAnalysisResponse(BaseModel):
    """Answer read from fraud-analyzer POST /analyses.

    Unknown fields are ignored. An unknown status is rejected, so the
    transaction stays in_progress.
    """

    transaction_id: int
    status: Literal["approved", "discarded"]


class TransactionEvent(BaseModel):
    """Published to the `transactions` exchange once a transaction is final.

    Every field is required, so the AsyncAPI schema marks them all required.
    The service fills event_id and occurred_at when it builds the event.
    """

    event_id: UUID
    occurred_at: datetime
    transaction_id: int
    customer_id: UUID
    amount: int
    status: Literal["approved", "discarded"]
    notification_type: NotificationType
