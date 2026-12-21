from datetime import UTC, datetime
from typing import Annotated, ClassVar
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field
from pymongo import ASCENDING, DESCENDING


class ScanLog(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    product_id: Annotated[str, Indexed()]
    result: str = "pending"
    ip: str | None = None
    user_agent: str | None = None
    location: str | None = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "scans"
        indexes: ClassVar[list] = [
            "product_id",
            [("product_id", ASCENDING), ("created_at", DESCENDING)],
        ]
