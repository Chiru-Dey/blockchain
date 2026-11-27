from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field

from blockchain.models.product import TxStatus


class CustodyStage(str, Enum):
    MANUFACTURED = "MANUFACTURED"
    SHIPPED = "SHIPPED"
    RECEIVED = "RECEIVED"
    SOLD = "SOLD"


class CustodyEvent(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    product_id: Indexed(str)
    from_party: str | None = None
    to_party: str
    stage: CustodyStage
    location: str | None = None
    actor_address: str | None = None
    data_hash: str
    tx_hash: str | None = None
    tx_status: TxStatus = TxStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "custody_events"