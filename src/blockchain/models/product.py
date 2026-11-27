from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field

from blockchain.models.custody import TxStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Product(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)  # public product id
    product_id_hash: Annotated[str, Indexed(unique=True)]  # bytes32 on-chain key
    name: str
    brand: str
    attributes: dict = Field(default_factory=dict)
    owner_id: Annotated[str, Indexed()]
    data_hash: str
    tx_hash: str | None = None
    tx_status: TxStatus = TxStatus.PENDING
    created_at: datetime = Field(default_factory=_utcnow)

    class Settings:
        name = "products"