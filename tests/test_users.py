"""User list endpoint (shipping recipient dropdown)."""

import pytest


@pytest.mark.usefixtures("db")
async def test_list_users_returns_all_users(client, manufacturer):
    """GET /users returns full list so frontend can filter client-side."""
    _, headers = manufacturer

    from blockchain.models import User

    await User(username="dist_alpha", hashed_password="x", role="distributor").insert()
    await User(username="dist_beta", hashed_password="x", role="distributor").insert()
    await User(username="retail_gamma", hashed_password="x", role="retailer").insert()

    r = await client.get("/users", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    usernames = [u["username"] for u in body]
    assert "dist_alpha" in usernames
    assert "dist_beta" in usernames
    assert "retail_gamma" in usernames
    # Sorted by username.
    assert usernames == sorted(usernames)
    for u in body:
        assert set(u) == {"id", "username", "role"}


@pytest.mark.usefixtures("db")
async def test_list_users_optional_q_filter(client, manufacturer):
    """Optional q filters server-side if provided."""
    _, headers = manufacturer

    from blockchain.models import User

    await User(
        username="Wholesaler_1", hashed_password="x", role="distributor"
    ).insert()
    await User(username="retail_gamma", hashed_password="x", role="retailer").insert()

    r = await client.get("/users?q=whole", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body) == 1
    assert body[0]["username"] == "Wholesaler_1"


@pytest.mark.usefixtures("db")
async def test_list_users_no_token_401(client):
    r = await client.get("/users")
    assert r.status_code == 401
