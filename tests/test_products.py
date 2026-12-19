"""Products CRUD, integrity endpoint, role guards, cross-user isolation, pagination."""

import pytest
from blockchain.models import UserRole


@pytest.mark.usefixtures("manufacturer")
async def test_create_product(client, manufacturer):
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={
        "name": "Paracetamol 500mg",
        "brand": "Acme Pharma",
        "attributes": {"batch": "B-2026-11", "size": 10, "sealed": True},
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "Paracetamol 500mg"
    assert body["tx_status"] == "pending"
    assert body["data_hash"].startswith("0x")
    assert len(body["data_hash"]) == 66
    assert body["owner_id"] == manufacturer[0]["id"]


@pytest.mark.usefixtures("manufacturer")
async def test_create_product_minimal_fields(client, manufacturer):
    """Only name and brand required; attributes optional."""
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={
        "name": "Minimal Drug", "brand": "Brand"
    })
    assert r.status_code == 201
    assert r.json()["attributes"] == {}


@pytest.mark.usefixtures("manufacturer")
async def test_create_product_invalid_empty_name(client, manufacturer):
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={
        "name": "", "brand": "B"
    })
    assert r.status_code == 422


@pytest.mark.usefixtures("manufacturer")
async def test_create_product_invalid_long_name(client, manufacturer):
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={
        "name": "x" * 201, "brand": "B"
    })
    assert r.status_code == 422


@pytest.mark.usefixtures("manufacturer")
async def test_list_products_scoped_to_owner(client, manufacturer):
    """Products list only returns current user's products."""
    _, headers = manufacturer
    await client.post("/products", headers=headers, json={"name": "Drug A", "brand": "B"})
    await client.post("/products", headers=headers, json={"name": "Drug B", "brand": "B"})
    r = await client.get("/products", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 2
    assert all(p["owner_id"] == manufacturer[0]["id"] for p in data["items"])
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["has_more"] is False


@pytest.mark.usefixtures("manufacturer", "manufacturer")
async def test_list_products_cross_user_isolation(client, manufacturer):
    """User A cannot see User B's products."""
    mfg1_user, mfg1_headers = manufacturer
    # Create second manufacturer via direct registration
    r = await client.post("/auth/register", json={
        "username": "mfg2_unique", "password": "supersecret123", "role": "manufacturer"
    })
    assert r.status_code == 201
    mfg2_user = r.json()
    r = await client.post("/auth/login", data={
        "username": "mfg2_unique", "password": "supersecret123"
    })
    assert r.status_code == 200
    mfg2_token = r.json()["access_token"]
    mfg2_headers = {"Authorization": f"Bearer {mfg2_token}"}

    await client.post("/products", headers=mfg1_headers, json={"name": "MFG1 Drug", "brand": "B"})
    await client.post("/products", headers=mfg2_headers, json={"name": "MFG2 Drug", "brand": "B"})

    r1 = await client.get("/products", headers=mfg1_headers)
    r2 = await client.get("/products", headers=mfg2_headers)

    assert len(r1.json()["items"]) == 1
    assert r1.json()["items"][0]["name"] == "MFG1 Drug"
    assert len(r2.json()["items"]) == 1
    assert r2.json()["items"][0]["name"] == "MFG2 Drug"


@pytest.mark.usefixtures("manufacturer")
async def test_list_products_pagination(client, manufacturer):
    """Pagination works correctly."""
    _, headers = manufacturer
    for i in range(5):
        await client.post("/products", headers=headers, json={"name": f"Drug {i}", "brand": "B"})

    r = await client.get("/products?page=1&page_size=2", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["has_more"] is True

    r = await client.get("/products?page=3&page_size=2", headers=headers)
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is False


@pytest.mark.usefixtures("manufacturer")
async def test_get_product_owner_access(client, manufacturer):
    """Owner can GET their product."""
    _, headers = manufacturer
    created = await client.post("/products", headers=headers, json={"name": "Drug X", "brand": "B"})
    pid = created.json()["id"]
    r = await client.get(f"/products/{pid}", headers=headers)
    assert r.status_code == 200
    assert r.json()["id"] == pid


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_get_product_non_owner_404(client, manufacturer, distributor):
    """Non-owner gets 404 (not 403 to avoid enumeration)."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    created = await client.post("/products", headers=mfg_headers, json={"name": "Drug Y", "brand": "B"})
    pid = created.json()["id"]

    r = await client.get(f"/products/{pid}", headers=dist_headers)
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_endpoint_matches(client, manufacturer):
    """Canonical hash survives Mongo round-trip via the API."""
    _, headers = manufacturer
    created = await client.post("/products", headers=headers, json={
        "name": "Drug Y", "brand": "B", "attributes": {"k": "v"}
    })
    pid = created.json()["id"]
    r = await client.get(f"/products/{pid}/integrity", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["matches"] is True
    assert body["stored_data_hash"] == body["recomputed_hash"]
    assert body["product_id"] == pid


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_integrity_endpoint_non_owner_404(client, manufacturer, distributor):
    """Non-owner cannot check integrity."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    created = await client.post("/products", headers=mfg_headers, json={"name": "Drug Z", "brand": "B"})
    pid = created.json()["id"]

    r = await client.get(f"/products/{pid}/integrity", headers=dist_headers)
    assert r.status_code == 404


@pytest.mark.usefixtures("distributor")
async def test_distributor_cannot_create_product(client, distributor):
    """Role guard: only manufacturers may create products."""
    _, headers = distributor
    r = await client.post("/products", headers=headers, json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403
    assert "manufacturer" in r.json()["detail"].lower()


@pytest.mark.usefixtures("wholesaler")
async def test_wholesaler_cannot_create_product(client, wholesaler):
    _, headers = wholesaler
    r = await client.post("/products", headers=headers, json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("retailer")
async def test_retailer_cannot_create_product(client, retailer):
    _, headers = retailer
    r = await client.post("/products", headers=headers, json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("customer")
async def test_customer_cannot_create_product(client, customer):
    _, headers = customer
    r = await client.post("/products", headers=headers, json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("manufacturer")
async def test_not_found_404(client, manufacturer):
    _, headers = manufacturer
    r = await client.get("/products/nonexistent-id", headers=headers)
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_not_found_404(client, manufacturer):
    _, headers = manufacturer
    r = await client.get("/products/nonexistent-id/integrity", headers=headers)
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_product_attributes_preserved(client, manufacturer):
    """Complex nested attributes survive round-trip."""
    _, headers = manufacturer
    attrs = {
        "batch": "B-2026-11",
        "temperature": {"min": 2, "max": 8, "unit": "celsius"},
        "ingredients": ["paracetamol", "starch"],
        "sealed": True,
        "count": 100,
    }
    r = await client.post("/products", headers=headers, json={
        "name": "Complex Drug", "brand": "Acme", "attributes": attrs
    })
    pid = r.json()["id"]
    r = await client.get(f"/products/{pid}", headers=headers)
    assert r.json()["attributes"] == attrs


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_detects_api_tamper(client, manufacturer):
    """If data is modified via API (not raw DB), integrity should detect it.
    
    Note: Current API doesn't have UPDATE endpoint, but this test documents
    expected behavior if one is added.
    """
    _, headers = manufacturer
    created = await client.post("/products", headers=headers, json={
        "name": "Original", "brand": "B", "attributes": {"k": "v"}
    })
    pid = created.json()["id"]
    original_hash = created.json()["data_hash"]

    # Simulate tamper by directly updating in DB (bypassing API)
    from blockchain.models import Product
    from blockchain.services.hashing import canonical_hash, product_payload
    p = await Product.get(pid)
    p.name = "TAMPERED"
    await p.save()

    r = await client.get(f"/products/{pid}/integrity", headers=headers)
    body = r.json()
    assert body["matches"] is False
    assert body["stored_data_hash"] == original_hash
    assert body["recomputed_hash"] != original_hash