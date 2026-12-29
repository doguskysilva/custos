from typing import Literal

from pydantic import BaseModel


class AnalysisRequest(BaseModel):
    """Body of POST /analyses. Only the fields this service uses are declared.

    Unknown fields are ignored, so callers may send more than this.
    """

    transaction_id: int
    amount: int


class AnalysisResponse(BaseModel):
    """Answer of POST /analyses."""

    transaction_id: int
    status: Literal["approved", "discarded"]
