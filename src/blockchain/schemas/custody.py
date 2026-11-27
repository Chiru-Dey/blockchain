from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from blockchain.models import CustodyAction, TxStatus


class CustodyTransferRequest(BaseModel):
    product_id: str
    action: CustodyAction
    to_party_id: str  # The new owner's user ID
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