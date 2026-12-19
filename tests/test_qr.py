"""QR code generation: owner-only access, URL format, PNG output."""

import pytest
from io import BytesIO
from PIL import Image

from blockchain.models import UserRole


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_qr_owner_can_download(client, manufacturer, distributor):
    """Product owner can download QR code as PNG."""
    mfg_user, mfg_headers = manufacturer
    r = await client.post("/products", headers=mfg_headers, json={
        "name": "Drug A", "brand": "Acme"
    })
    pid = r.json()["id"]

    r = await client.get(f"/products/{pid}/qr", headers=mfg_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["content-disposition"].startswith("attachment")

    # Verify it's a valid PNG
    img = Image.open(BytesIO(r.content))
    assert img.format == "PNG"
    assert img.size[0] > 0 and img.size[1] > 0


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_qr_non_owner_403(client, manufacturer, distributor):
    """Non-owner cannot download QR code."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug B", "brand": "Acme"})
    pid = r.json()["id"]

    # Transfer to distributor
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })
    await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "RECEIVED"
    })

    # Manufacturer (no longer owner) tries to download
    r = await client.get(f"/products/{pid}/qr", headers=mfg_headers)
    assert r.status_code == 403
    assert "owner" in r.json()["detail"].lower()


@pytest.mark.usefixtures("manufacturer")
async def test_qr_nonexistent_404(client, manufacturer):
    _, headers = manufacturer
    r = await client.get("/products/nonexistent/qr", headers=headers)
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_qr_url_contains_product_id(client, manufacturer):
    """QR code encodes verify URL with product ID."""
    try:
        from pyzbar.pyzbar import decode
    except ImportError:
        pytest.skip("pyzbar not installed")
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={"name": "Drug C", "brand": "Acme"})
    pid = r.json()["id"]

    r = await client.get(f"/products/{pid}/qr", headers=headers)
    assert r.status_code == 200

    # Decode QR to verify URL
    from PIL import Image
    from io import BytesIO

    img = Image.open(BytesIO(r.content))
    decoded = decode(img)
    assert len(decoded) == 1
    url = decoded[0].data.decode()
    assert pid in url
    assert "/verify/" in url


@pytest.mark.usefixtures("manufacturer")
async def test_qr_different_products_different_codes(client, manufacturer):
    """Different products generate different QR codes."""
    _, headers = manufacturer
    r1 = await client.post("/products", headers=headers, json={"name": "Drug D", "brand": "Acme"})
    r2 = await client.post("/products", headers=headers, json={"name": "Drug E", "brand": "Acme"})
    pid1, pid2 = r1.json()["id"], r2.json()["id"]

    qr1 = await client.get(f"/products/{pid1}/qr", headers=headers)
    qr2 = await client.get(f"/products/{pid2}/qr", headers=headers)

    assert qr1.content != qr2.content


@pytest.mark.usefixtures("manufacturer")
async def test_qr_unauthorized_no_token(client):
    r = await client.post("/products", json={"name": "Drug F", "brand": "Acme"})
    # This will fail auth, but let's check the QR endpoint requires auth
    pid = "some-id"
    r = await client.get(f"/products/{pid}/qr")
    assert r.status_code == 401