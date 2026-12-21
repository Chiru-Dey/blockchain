from datetime import datetime
from typing import Annotated, ClassVar
from uuid import uuid4

from beanie import Document, Indexed
from pydantic import Field


class RevokedToken(Document):
    """JWTs that have been revoked (e.g. via logout) before their natural expiry.

    jti is the unique token ID embedded in the JWT at issuance time.
    expires_at mirrors the JWT's exp claim so the document can be cleaned up.
    """

    id: str = Field(default_factory=lambda: uuid4().hex)
    jti: Annotated[str, Indexed(unique=True)]
    expires_at: datetime

    class Settings:
        name = "revoked_tokens"
        indexes: ClassVar[list] = [
            "jti",
            "expires_at",
        ]
