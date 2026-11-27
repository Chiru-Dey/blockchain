from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class TxStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class Product(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    # bytes32 hex used as the on-chain key and for QR verification
    product_id_hash: Indexed(str, unique=True)
    name: str
    brand: str
    attributes: dict = Field(default_factory=dict)
    owner_id: str
    data_hash: str
    tx_hash: str | None = None
    tx_status: TxStatus = TxStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "products"