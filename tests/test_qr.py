"""QR code generation: owner-only access, URL format, PNG output."""

from io import BytesIO

import pytest
from PIL import Image


async def authed(client, token):
    """Set the httpOnly auth cookie on the shared test client."""
    if token:
        client.cookies.set("access_token", token)
    else:
        client.cookies.set("access_token", "")


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_qr_owner_can_download(client, manufacturer, distributor):
    """Product owner can download QR code as PNG."""
    _mfg_user, mfg_token = manufacturer
    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug A", "brand": "Acme"})
    pid = r.json()["id"]

    await authed(client, mfg_token)
    r = await client.get(f"/products/{pid}/qr")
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
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug B", "brand": "Acme"})
    pid = r.json()["id"]

    # Transfer to distributor
    await authed(client, mfg_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )
    await authed(client, dist_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "RECEIVED"},
    )

    # Manufacturer (no longer owner) tries to download
    await authed(client, mfg_token)
    r = await client.get(f"/products/{pid}/qr")
    assert r.status_code == 403
    assert "owner" in r.json()["detail"].lower()


@pytest.mark.usefixtures("manufacturer")
async def test_qr_nonexistent_404(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.get("/products/nonexistent/qr")
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_qr_url_contains_product_id(client, manufacturer):
    """QR code encodes verify URL with product ID."""
    try:
        from pyzbar.pyzbar import decode
    except ImportError:
        pytest.skip("pyzbar not installed")
    _, token = manufacturer
    await authed(client, token)
    r = await client.post("/products", json={"name": "Drug C", "brand": "Acme"})
    pid = r.json()["id"]

    await authed(client, token)
    r = await client.get(f"/products/{pid}/qr")
    assert r.status_code == 200

    # Decode QR to verify URL
    from io import BytesIO

    from PIL import Image

    img = Image.open(BytesIO(r.content))
    decoded = decode(img)
    assert len(decoded) == 1
    url = decoded[0].data.decode()
    assert pid in url
    assert "/verify/" in url


@pytest.mark.usefixtures("manufacturer")
async def test_qr_different_products_different_codes(client, manufacturer):
    """Different products generate different QR codes."""
    _, token = manufacturer
    await authed(client, token)
    r1 = await client.post("/products", json={"name": "Drug D", "brand": "Acme"})
    r2 = await client.post("/products", json={"name": "Drug E", "brand": "Acme"})
    pid1, pid2 = r1.json()["id"], r2.json()["id"]

    await authed(client, token)
    qr1 = await client.get(f"/products/{pid1}/qr")
    qr2 = await client.get(f"/products/{pid2}/qr")

    assert qr1.content != qr2.content


@pytest.mark.usefixtures("manufacturer")
async def test_qr_unauthorized_no_token(client, manufacturer):
    """QR endpoint requires authentication (401 without valid cookie)."""
    # First, log in as manufacturer to create a product
    _, token = manufacturer
    await authed(client, token)
    r = await client.post("/products", json={"name": "Drug F", "brand": "Acme"})
    assert r.status_code == 201
    pid = r.json()["id"]

    # Now clear the cookie and try to access the QR — should get 401
    client.cookies.set("access_token", "")
    r = await client.get(f"/products/{pid}/qr")
    assert r.status_code == 401
