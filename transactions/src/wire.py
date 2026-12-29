from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from .models import Status, TransactionBase

NotificationType = Literal["email", "push", "sms"]


class TransactionIn(TransactionBase):
    # Request only: not stored, so it is not a column and not in the response.
    notification_type: NotificationType = "push"


class TransactionOut(TransactionBase):
    id: int
    status: str = Status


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
    """Published to the `transactions` exchange once a transaction is final."""

    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    transaction_id: int
    customer_id: UUID
    amount: int
    status: Literal["approved", "discarded"]
    notification_type: NotificationType
