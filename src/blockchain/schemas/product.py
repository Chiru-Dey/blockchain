from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

from blockchain.models import TxStatus

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    has_more: bool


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
    last_action: str | None = None
    last_tx_status: str | None = None


class IntegrityOut(BaseModel):
    product_id: str
    stored_data_hash: str
    recomputed_hash: str
    matches: bool