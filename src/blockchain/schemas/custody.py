from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

from blockchain.models import CustodyAction, TxStatus

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    has_more: bool


class CustodyTransferRequest(BaseModel):
    product_id: str
    action: CustodyAction
    to_party_id: str | None = None  # Required for SHIPPED/SOLD, ignored for RECEIVED
    location: str | None = None
    notes: str | None = None


class CustodyEventOut(BaseModel):
    id: str
    product_id: str
    action: CustodyAction
    actor_id: str
    actor_role: str
    location: str | None = None
    notes: str | None = None
    event_hash: str
    tx_hash: str | None
    tx_status: TxStatus
    created_at: datetime