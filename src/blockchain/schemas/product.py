from datetime import datetime

from pydantic import BaseModel, Field

from blockchain.models import TxStatus


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str = Field(min_length=1, max_length=100)
    attributes: dict = Field(default_factory=dict)


class ProductOut(BaseModel):
    id: str
    product_id_hash: str
    name: str
    brand: str
    attributes: dict
    owner_id: str
    data_hash: str
    tx_hash: str | None
    tx_status: TxStatus
    created_at: datetime


class IntegrityOut(BaseModel):
    product_id: str
    stored_data_hash: str
    recomputed_hash: str
    matches: bool