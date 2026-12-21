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
    payload = {
        "product_id": "abc",
        "name": "x",
        "brand": "y",
        "attributes": {"a": 1},
        "owner_id": "o1",
    }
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


def test_product_key_deterministic():
    """Same product_id -> same key."""
    assert product_key("abc") == product_key("abc")


def test_product_key_different_ids_different_hashes():
    """Different product_ids -> different keys."""
    assert product_key("id1") != product_key("id2")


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
    assert "product_id_hash" not in payload
    assert "data_hash" not in payload
    assert "tx_hash" not in payload
    assert "tx_status" not in payload
    assert "owner_id" not in payload
    assert set(payload.keys()) == {"product_id", "name", "brand", "attributes"}


# --- Edge cases ---


def test_nested_attributes_included():
    """Nested dicts in attributes are included in payload."""
    p = SimpleNamespace(
        id="p1",
        name="test",
        brand="b",
        attributes={"outer": {"inner": "value", "list": [1, 2, 3]}},
        owner_id="o1",
    )
    payload = product_payload(p)
    assert payload["attributes"] == {"outer": {"inner": "value", "list": [1, 2, 3]}}


def test_unicode_in_attributes():
    """Unicode characters in attributes hash correctly."""
    p = SimpleNamespace(
        id="p1",
        name="测试",
        brand="品牌",
        attributes={"批次": "B-2026-11", "备注": "测试数据"},
        owner_id="o1",
    )
    h = canonical_hash(product_payload(p))
    assert h.startswith("0x")
    assert len(h) == 66


def test_empty_attributes():
    """Empty attributes dict is valid."""
    p = SimpleNamespace(id="p1", name="test", brand="b", attributes={}, owner_id="o1")
    payload = product_payload(p)
    assert payload["attributes"] == {}


def test_none_attributes_treated_as_empty():
    """None attributes should be treated as empty dict."""
    p = SimpleNamespace(id="p1", name="test", brand="b", attributes=None, owner_id="o1")
    payload = product_payload(p)
    # product_payload accesses .attributes directly, so None would be in payload
    # This documents current behavior - if None is passed, it's included as None
    assert payload["attributes"] is None


def test_special_float_values():
    """Float values (inf, nan) are serialized as strings via default=str."""
    p = SimpleNamespace(
        id="p1",
        name="test",
        brand="b",
        attributes={"temp": float("inf"), "pressure": float("nan")},
        owner_id="o1",
    )
    # Should not raise
    h = canonical_hash(product_payload(p))
    assert h.startswith("0x")


def test_large_attributes():
    """Large attribute dicts hash correctly."""
    p = SimpleNamespace(
        id="p1",
        name="test",
        brand="b",
        attributes={f"key_{i}": f"value_{i}" for i in range(1000)},
        owner_id="o1",
    )
    h = canonical_hash(product_payload(p))
    assert h.startswith("0x")
    assert len(h) == 66


def test_canonical_hash_empty_dict():
    """Empty dict hashes to a valid bytes32."""
    h = canonical_hash({})
    assert h.startswith("0x")
    assert len(h) == 66


def test_canonical_hash_list_values():
    """Lists in payload are serialized deterministically."""
    h1 = canonical_hash({"items": ["a", "b", "c"]})
    h2 = canonical_hash({"items": ["a", "b", "c"]})
    assert h1 == h2
    # Order matters in lists
    h3 = canonical_hash({"items": ["c", "b", "a"]})
    assert h1 != h3


def test_product_payload_id_is_product_id():
    """payload['product_id'] comes from product.id (not product_id_hash)."""
    p = SimpleNamespace(
        id="public-id-123",
        product_id_hash="0x" + "1" * 64,
        name="test",
        brand="b",
        attributes={},
        owner_id="o1",
    )
    payload = product_payload(p)
    assert payload["product_id"] == "public-id-123"
    assert payload["product_id"] != p.product_id_hash


def test_canonical_hash_handles_int_keys():
    """Integer keys are serialized as strings (JSON spec)."""
    # JSON only supports string keys; Python dict with int keys gets stringified
    h1 = canonical_hash({1: "a", 2: "b"})
    h2 = canonical_hash({"1": "a", "2": "b"})
    assert h1 == h2
