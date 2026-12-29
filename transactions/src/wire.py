from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from .models import Status, TransactionBase


class TransactionIn(TransactionBase):
    pass


class TransactionOut(TransactionBase):
    id: int
    status: str = Status


class FraudAnalysisRequest(BaseModel):
    """Body sent to fraud-analyzer POST /analyses (see contracts/)."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: int
    customer_id: UUID
    amount: int
    origin: str


class FraudAnalysisResponse(BaseModel):
    """Answer read from fraud-analyzer POST /analyses (see contracts/)."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: int
    status: Literal["approved", "discarded"]
