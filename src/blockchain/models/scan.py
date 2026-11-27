from datetime import datetime, timezone
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class ScanLog(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    product_id: Indexed(str)
    ip: str | None = None
    location: str | None = None
    user_agent: str | None = None
    scanned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "scan_logs"