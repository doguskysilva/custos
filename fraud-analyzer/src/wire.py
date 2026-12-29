from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AnalysisRequest(BaseModel):
    """Body of POST /analyses (see contracts/)."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: int
    customer_id: UUID
    amount: int
    origin: str


class AnalysisResponse(BaseModel):
    """Answer of POST /analyses (see contracts/)."""

    model_config = ConfigDict(extra="forbid")

    transaction_id: int
    status: Literal["approved", "discarded"]
