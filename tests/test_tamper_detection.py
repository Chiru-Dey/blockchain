"""Tamper detection: the single most important correctness proof.

Replaces the old scripts/tamper_demo.py with proper assertions.
"""

import pytest

from blockchain.models import Product
from blockchain.services.hashing import canonical_hash, product_payload


@pytest.mark.usefixtures("db")
async def test_hash_survives_mongo_round_trip():
    """Inserting and re-fetching must not change the stored hash.

    If this fails, either canonical_hash is non-deterministic, or
    product_payload includes a field whose serialization changes on
    BSON round-trip (e.g. datetime microseconds -> milliseconds).
    """
    original = Product(
        id="rt-test",
        product_id_hash="0x" + "1" * 64,
        name="Paracetamol 500mg",
        brand="Acme Pharma",
        attributes={"batch": "B-2026-11", "size": 10, "sealed": True},
        owner_id="owner-1",
        data_hash="placeholder",
    )
    original.data_hash = canonical_hash(product_payload(original))
    await original.insert()

    fetched = await Product.get("rt-test")
    assert fetched is not None
    recomputed = canonical_hash(product_payload(fetched))
    assert recomputed == fetched.data_hash, (
        f"Hash drifted after Mongo round-trip! "
        f"stored={fetched.data_hash} recomputed={recomputed}"
    )


@pytest.mark.usefixtures("db")
async def test_tamper_detected_via_raw_update():
    """A direct DB write that bypasses the API must be detectable.

    This simulates an attacker with direct DB access (or a rogue admin)
    modifying a product. The stored data_hash is unchanged, but the
    recomputed hash now diverges — this is the entire value proposition.
    """
    p = Product(
        id="tamper-test",
        product_id_hash="0x" + "2" * 64,
        name="Paracetamol 500mg",
        brand="Acme Pharma",
        attributes={"batch": "B-2026-11"},
        owner_id="owner-1",
        data_hash="placeholder",
    )
    p.data_hash = canonical_hash(product_payload(p))
    await p.insert()

    # Simulate attack: raw $set, bypassing any API-layer hash recomputation.
    await Product.find_one(Product.id == "tamper-test").update(
        {"$set": {"name": "Paracetamol 500mg (COUNTERFEIT)"}}
    )

    p2 = await Product.get("tamper-test")
    assert p2.name == "Paracetamol 500mg (COUNTERFEIT)"
    assert p2.data_hash == p.data_hash, "stored hash must NOT change on tamper"
    recomputed = canonical_hash(product_payload(p2))
    assert recomputed != p2.data_hash, (
        "Tamper was NOT detected — canonical_hash or product_payload "
        "is not covering the mutated field."
    )


@pytest.mark.usefixtures("db")
async def test_attributes_mutation_detected():
    """Even subtle tampering (changing a single attribute) must be caught."""
    p = Product(
        id="attr-tamper",
        product_id_hash="0x" + "3" * 64,
        name="Drug X",
        brand="B",
        attributes={"batch": "B-2026-11", "expiry": "2027-12"},
        owner_id="o",
        data_hash="placeholder",
    )
    p.data_hash = canonical_hash(product_payload(p))
    await p.insert()

    await Product.find_one(Product.id == "attr-tamper").update(
        {"$set": {"attributes.expiry": "2099-12"}}  # extend expiry
    )

    p2 = await Product.get("attr-tamper")
    assert canonical_hash(product_payload(p2)) != p2.data_hash
