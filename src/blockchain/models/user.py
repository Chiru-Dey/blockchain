from datetime import datetime, timezone
from enum import Enum
from typing import Annotated
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class UserRole(str, Enum):
    MANUFACTURER = "manufacturer"
    DISTRIBUTOR = "distributor"
    WHOLESALER = "wholesaler"
    RETAILER = "retailer"
    CUSTOMER = "customer"


class User(Document):
    id: str = Field(default_factory=lambda: uuid4().hex)
    username: Annotated[str, Indexed(unique=True)]
    hashed_password: str
    role: UserRole
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "users"