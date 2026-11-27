"""Products CRUD, integrity endpoint, role guards."""

import pytest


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
    assert body["tx_status"] == "pending"  # no chain yet — Phase 2
    assert body["data_hash"].startswith("0x")
    assert len(body["data_hash"]) == 66


@pytest.mark.usefixtures("manufacturer")
async def test_list_products_scoped_to_owner(client, manufacturer):
    _, headers = manufacturer
    await client.post("/products", headers=headers, json={
        "name": "Drug A", "brand": "B"
    })
    r = await client.get("/products", headers=headers)
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["name"] == "Drug A"


@pytest.mark.usefixtures("manufacturer")
async def test_get_product(client, manufacturer):
    _, headers = manufacturer
    created = await client.post("/products", headers=headers, json={
        "name": "Drug X", "brand": "B"
    })
    pid = created.json()["id"]
    r = await client.get(f"/products/{pid}", headers=headers)
    assert r.status_code == 200
    assert r.json()["id"] == pid


@pytest.mark.usefixtures("manufacturer")
async def test_integrity_endpoint_matches(client, manufacturer):
    """The core gate: canonical hash survives Mongo round-trip via the API."""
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


@pytest.mark.usefixtures("distributor")
async def test_distributor_cannot_create_product(client, distributor):
    """Role guard: only manufacturers may create products."""
    _, headers = distributor
    r = await client.post("/products", headers=headers, json={
        "name": "Nope", "brand": "X"
    })
    assert r.status_code == 403
    assert "manufacturer" in r.json()["detail"].lower()


@pytest.mark.usefixtures("manufacturer")
async def test_not_found_404(client, manufacturer):
    _, headers = manufacturer
    r = await client.get("/products/nonexistent-id", headers=headers)
    assert r.status_code == 404