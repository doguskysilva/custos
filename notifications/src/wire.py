from typing import Literal
from uuid import UUID

from pydantic import BaseModel

NotificationType = Literal["email", "push", "sms"]


class TransactionEvent(BaseModel):
    """What this service reads from a transaction event.

    Only the fields used here are declared. Unknown fields are ignored, so the
    producer may send more.
    """

    event_id: UUID
    transaction_id: int
    status: Literal["approved", "discarded"]
    notification_type: NotificationType
