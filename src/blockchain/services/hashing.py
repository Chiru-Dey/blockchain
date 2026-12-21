"""Canonical, deterministic hashing.

The payload built here is hashed at creation time AND re-hashed at verification
time. Both paths MUST produce byte-identical JSON, or verification breaks.

Rules:
  - sort_keys=True, fixed separators, ensure_ascii=False
  - NEVER include datetimes (BSON truncates microseconds -> hash drift)
  - attributes must contain only JSON scalars / lists / dicts
"""

import hashlib
import json
from typing import Any


def canonical_hash(payload: dict) -> str:
    """Return a 0x-prefixed sha256 hex digest (32 bytes -> Solidity bytes32)."""
    blob = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return "0x" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def product_key(product_id: str) -> str:
    """Derive the on-chain bytes32 key from the public product id."""
    return canonical_hash({"product_id": product_id})


def product_payload(product: Any) -> dict:
    """Immutable fields only. Used at creation and at verification.

    owner_id is intentionally excluded: ownership legitimately changes via
    custody transfers (which are separately anchored on-chain as custody
    events). Including it here would make /integrity report a false
    tamper-positive after every lawful SHIPPED/SOLD.
    """
    return {
        "product_id": product.id,
        "name": product.name,
        "brand": product.brand,
        "attributes": product.attributes,
    }
