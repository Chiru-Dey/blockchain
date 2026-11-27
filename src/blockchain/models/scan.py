from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class ScanLog(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    product_id: Annotated[str, Indexed()]
    result: str = "pending"          
    ip: str | None = None
    user_agent: str | None = None
    location: str | None = None  

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "scans"