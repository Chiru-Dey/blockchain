from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, field_validator

from blockchain.models import TxStatus

T = TypeVar("T")

MAX_ATTRIBUTES_BYTES = 10_000
MAX_ATTRIBUTES_DEPTH = 5


def _depth(obj: Any, level: int = 0) -> int:
    if level > MAX_ATTRIBUTES_DEPTH:
        return level
    if isinstance(obj, dict):
        return max((_depth(v, level + 1) for v in obj.values()), default=level)
    if isinstance(obj, list):
        return max((_depth(v, level + 1) for v in obj), default=level)
    return level


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    has_more: bool


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str = Field(min_length=1, max_length=100)
    attributes: dict = Field(default_factory=dict)

    @field_validator("attributes")
    @classmethod
    def validate_attributes(cls, v: dict) -> dict:
        import json

        serialized = json.dumps(v, default=str)
        if len(serialized.encode("utf-8")) > MAX_ATTRIBUTES_BYTES:
            raise ValueError(
                f"attributes exceed {MAX_ATTRIBUTES_BYTES} bytes when serialized"
            )
        if _depth(v) > MAX_ATTRIBUTES_DEPTH:
            raise ValueError(
                f"attributes nesting depth exceeds {MAX_ATTRIBUTES_DEPTH} levels"
            )
        return v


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