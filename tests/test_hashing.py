"""Core invariants of canonical hashing.

These MUST never regress — the entire tamper-detection story depends on them.
"""

from types import SimpleNamespace

from blockchain.services.hashing import (
    canonical_hash,
    product_key,
    product_payload,
)


def test_deterministic():
    """Same payload -> identical hash, every time."""
    payload = {"product_id": "abc", "name": "x", "brand": "y",
               "attributes": {"a": 1}, "owner_id": "o1"}
    assert canonical_hash(payload) == canonical_hash(payload)


def test_key_order_does_not_matter():
    """Dicts with same keys in different order must hash identically.

    This is why we use sort_keys=True — without it, Python dict ordering
    (insertion order since 3.7) would make two logically identical records
    hash differently.
    """
    a = {"b": 1, "a": 2}
    b = {"a": 2, "b": 1}
    assert canonical_hash(a) == canonical_hash(b)


def test_bytes32_format():
    """Output must be 0x-prefixed, 66 chars total (2 + 64 hex = 32 bytes).

    This is the format Solidity bytes32 expects.
    """
    h = canonical_hash({"a": 1})
    assert h.startswith("0x")
    assert len(h) == 66
    int(h, 16)  # must be valid hex


def test_product_key_derived_from_id():
    h = product_key("test-id-123")
    assert h.startswith("0x")
    assert len(h) == 66


def test_payload_excludes_volatile_fields():
    """product_payload must NOT include created_at.

    BSON stores datetime with millisecond precision; Python datetime has
    microseconds. If created_at were in the payload, hashes would drift
    after every Mongo round-trip.

    We use SimpleNamespace here to avoid initializing Beanie Documents,
    which requires a DB connection.
    """
    p = SimpleNamespace(
        id="p1",
        product_id_hash="0x" + "0" * 64,
        name="test",
        brand="b",
        attributes={"k": "v"},
        owner_id="owner1",
        data_hash="0x" + "0" * 64,
        created_at="2026-01-01T00:00:00Z",  # even if present, must be excluded
    )
    payload = product_payload(p)
    assert "created_at" not in payload
    assert set(payload.keys()) == {
        "product_id", "name", "brand", "attributes", "owner_id"
    }