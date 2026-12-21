from datetime import UTC, datetime
from enum import Enum
from typing import Annotated
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class CustodyAction(str, Enum):
    MANUFACTURED = "MANUFACTURED"
    SHIPPED = "SHIPPED"
    RECEIVED = "RECEIVED"
    SOLD = "SOLD"


class TxStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class CustodyEvent(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    product_id: Annotated[str, Indexed()]
    action: CustodyAction
    actor_id: Annotated[str, Indexed()]
    actor_role: str
    location: str | None = None
    notes: str | None = None
    event_hash: str
    tx_hash: str | None = None
    tx_status: TxStatus = TxStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "custody_events"
