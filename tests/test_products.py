"""Products CRUD, integrity endpoint, role guards, cross-user isolation, pagination."""

import pytest


async def authed(client, token):
    """Set the httpOnly auth cookie on the shared test client."""
    if token:
        client.cookies.set("access_token", token)
    else:
        client.cookies.set("access_token", "")


@pytest.mark.usefixtures("manufacturer")
async def test_create_product(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products",
        json={
            "name": "Paracetamol 500mg",
            "brand": "Acme Pharma",
            "attributes": {"batch": "B-2026-11", "size": 10, "sealed": True},
        },
    )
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
    _, token = manufacturer
    await authed(client, token)
    r = await client.post("/products", json={"name": "Minimal Drug", "brand": "Brand"})
    assert r.status_code == 201
    assert r.json()["attributes"] == {}


@pytest.mark.usefixtures("manufacturer")
async def test_create_product_invalid_empty_name(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.post("/products", json={"name": "", "brand": "B"})
    assert r.status_code == 422


@pytest.mark.usefixtures("manufacturer")
async def test_create_product_invalid_long_name(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.post("/products", json={"name": "x" * 201, "brand": "B"})
    assert r.status_code == 422


@pytest.mark.usefixtures("manufacturer")
async def test_list_products_scoped_to_owner(client, manufacturer):
    """Products list only returns current user's products."""
    _, token = manufacturer
    await authed(client, token)
    await client.post("/products", json={"name": "Drug A", "brand": "B"})
    await client.post("/products", json={"name": "Drug B", "brand": "B"})
    await authed(client, token)
    r = await client.get("/products")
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
    _mfg1_user, _ = manufacturer
    # mfg1 is already logged in via the fixture; save its cookie
    mfg1_cookie = client.cookies.get("access_token")

    # Create + log in as second manufacturer
    r = await client.post(
        "/auth/register",
        json={
            "username": "mfg2_unique",
            "password": "supersecret123",
            "role": "manufacturer",
        },
    )
    assert r.status_code == 201
    r = await client.post(
        "/auth/login", data={"username": "mfg2_unique", "password": "supersecret123"}
    )
    assert r.status_code == 200
    mfg2_cookie = r.cookies.get("access_token")

    # mfg1 creates a product (switch back to mfg1's cookie)
    client.cookies.set("access_token", mfg1_cookie)
    await client.post(
        "/products", json={"name": "MFG1 Drug", "brand": "B"}
    )

    # mfg2 creates a product (switch to mfg2's cookie)
    client.cookies.set("access_token", mfg2_cookie)
    await client.post(
        "/products", json={"name": "MFG2 Drug", "brand": "B"}
    )

    # mfg1 lists products (switch back to mfg1's cookie)
    client.cookies.set("access_token", mfg1_cookie)
    r1 = await client.get("/products")

    # mfg2 lists products (switch to mfg2's cookie)
    client.cookies.set("access_token", mfg2_cookie)
    r2 = await client.get("/products")

    assert len(r1.json()["items"]) == 1
    assert r1.json()["items"][0]["name"] == "MFG1 Drug"
    assert len(r2.json()["items"]) == 1
    assert r2.json()["items"][0]["name"] == "MFG2 Drug"


@pytest.mark.usefixtures("manufacturer")
async def test_list_products_pagination(client, manufacturer):
    """Pagination works correctly."""
    _, token = manufacturer
    await authed(client, token)
    for i in range(5):
        await client.post("/products", json={"name": f"Drug {i}", "brand": "B"})

    await authed(client, token)
    r = await client.get("/products?page=1&page_size=2")
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["has_more"] is True

    r = await client.get("/products?page=3&page_size=2")
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is False


@pytest.mark.usefixtures("manufacturer")
async def test_get_product_owner_access(client, manufacturer):
    """Owner can GET their product."""
    _, token = manufacturer
    await authed(client, token)
    created = await client.post("/products", json={"name": "Drug X", "brand": "B"})
    pid = created.json()["id"]
    await authed(client, token)
    r = await client.get(f"/products/{pid}")
    assert r.status_code == 200
    assert r.json()["id"] == pid


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_get_product_non_owner_404(client, manufacturer, distributor):
    """Non-owner gets 404 (not 403 to avoid enumeration)."""
    _mfg_user, mfg_token = manufacturer
    _dist_user, dist_token = distributor

    await authed(client, mfg_token)
    created = await client.post("/products", json={"name": "Drug Y", "brand": "B"})
    pid = created.json()["id"]

    await authed(client, dist_token)
    r = await client.get(f"/products/{pid}")
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_endpoint_matches(client, manufacturer):
    """Canonical hash survives Mongo round-trip via the API."""
    _, token = manufacturer
    await authed(client, token)
    created = await client.post(
        "/products",
        json={"name": "Drug Y", "brand": "B", "attributes": {"k": "v"}},
    )
    pid = created.json()["id"]
    await authed(client, token)
    r = await client.get(f"/products/{pid}/integrity")
    assert r.status_code == 200
    body = r.json()
    assert body["matches"] is True
    assert body["stored_data_hash"] == body["recomputed_hash"]
    assert body["product_id"] == pid


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_integrity_endpoint_non_owner_404(client, manufacturer, distributor):
    """Non-owner cannot check integrity."""
    _mfg_user, mfg_token = manufacturer
    _dist_user, dist_token = distributor

    await authed(client, mfg_token)
    created = await client.post("/products", json={"name": "Drug Z", "brand": "B"})
    pid = created.json()["id"]

    await authed(client, dist_token)
    r = await client.get(f"/products/{pid}/integrity")
    assert r.status_code == 404


@pytest.mark.usefixtures("distributor")
async def test_distributor_cannot_create_product(client, distributor):
    """Role guard: only manufacturers may create products."""
    _, token = distributor
    await authed(client, token)
    r = await client.post("/products", json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403
    assert "manufacturer" in r.json()["detail"].lower()


@pytest.mark.usefixtures("wholesaler")
async def test_wholesaler_cannot_create_product(client, wholesaler):
    _, token = wholesaler
    await authed(client, token)
    r = await client.post("/products", json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("retailer")
async def test_retailer_cannot_create_product(client, retailer):
    _, token = retailer
    await authed(client, token)
    r = await client.post("/products", json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("customer")
async def test_customer_cannot_create_product(client, customer):
    _, token = customer
    await authed(client, token)
    r = await client.post("/products", json={"name": "Nope", "brand": "X"})
    assert r.status_code == 403


@pytest.mark.usefixtures("manufacturer")
async def test_not_found_404(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.get("/products/nonexistent-id")
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_not_found_404(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.get("/products/nonexistent-id/integrity")
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_product_attributes_preserved(client, manufacturer):
    """Complex nested attributes survive round-trip."""
    _, token = manufacturer
    await authed(client, token)
    attrs = {
        "batch": "B-2026-11",
        "temperature": {"min": 2, "max": 8, "unit": "celsius"},
        "ingredients": ["paracetamol", "starch"],
        "sealed": True,
        "count": 100,
    }
    r = await client.post(
        "/products",
        json={"name": "Complex Drug", "brand": "Acme", "attributes": attrs},
    )
    pid = r.json()["id"]
    await authed(client, token)
    r = await client.get(f"/products/{pid}")
    assert r.json()["attributes"] == attrs


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_detects_api_tamper(client, manufacturer):
    """If data is modified via API (not raw DB), integrity should detect it.

    Note: Current API doesn't have UPDATE endpoint, but this test documents
    expected behavior if one is added.
    """
    _, token = manufacturer
    await authed(client, token)
    created = await client.post(
        "/products",
        json={"name": "Original", "brand": "B", "attributes": {"k": "v"}},
    )
    pid = created.json()["id"]
    original_hash = created.json()["data_hash"]

    # Simulate tamper by directly updating in DB (bypassing API)
    from blockchain.models import Product

    p = await Product.get(pid)
    p.name = "TAMPERED"
    await p.save()

    await authed(client, token)
    r = await client.get(f"/products/{pid}/integrity")
    body = r.json()
    assert body["matches"] is False
    assert body["stored_data_hash"] == original_hash
    assert body["recomputed_hash"] != original_hash
