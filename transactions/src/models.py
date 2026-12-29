from typing import Literal, Optional
from uuid import UUID

from sqlalchemy import Numeric
from sqlmodel import Field, SQLModel

Origin = Literal["app", "web", "internal"]
Status = Literal["in_progress", "approved", "discarded"]


class TransactionBase(SQLModel):
    # Non-table model: this is what validates requests and shapes responses.
    customer_id: UUID
    amount: int
    origin: str = Origin


class Transaction(TransactionBase, table=True):
    __tablename__ = "transactions"

    id: Optional[int] = Field(default=None, primary_key=True, index=True)
    customer_id: UUID = Field(index=True, nullable=True)
    amount: int = Field(sa_type=Numeric, nullable=True)
    origin: str = Field(nullable=True)
    status: str = Field(default="in_progress", nullable=True)
