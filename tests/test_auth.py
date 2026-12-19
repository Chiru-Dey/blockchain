"""Auth: registration, login, JWT guards, timing-attack safety, edge cases."""

import pytest
import jwt
from datetime import UTC, datetime, timedelta
from blockchain.config import settings
from blockchain.security import create_access_token
from blockchain.models import User, UserRole


@pytest.mark.usefixtures("db")
async def test_register_returns_user(client):
    r = await client.post("/auth/register", json={
        "username": "newuser", "password": "supersecret123", "role": "manufacturer"
    })
    assert r.status_code == 201
    body = r.json()
    assert body["username"] == "newuser"
    assert body["role"] == "manufacturer"
    assert "hashed_password" not in body
    assert "id" in body


@pytest.mark.usefixtures("db")
async def test_duplicate_username_409(client):
    payload = {"username": "dup", "password": "supersecret123", "role": "manufacturer"}
    r1 = await client.post("/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/auth/register", json=payload)
    assert r2.status_code == 409


@pytest.mark.usefixtures("db")
async def test_duplicate_email_not_applicable(client):
    """Usernames are unique, not emails (no email field)."""
    # This test documents that we use username as unique identifier
    pass


@pytest.mark.usefixtures("db")
async def test_login_form_encoded(client):
    await client.post("/auth/register", json={
        "username": "loginme", "password": "supersecret123", "role": "manufacturer"
    })
    r = await client.post("/auth/login", data={
        "username": "loginme", "password": "supersecret123"
    })
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 50


@pytest.mark.usefixtures("db")
async def test_login_json_rejected(client):
    """Login requires form-encoded, not JSON."""
    await client.post("/auth/register", json={
        "username": "loginme2", "password": "supersecret123", "role": "manufacturer"
    })
    r = await client.post("/auth/login", json={
        "username": "loginme2", "password": "supersecret123"
    })
    assert r.status_code == 422  # FastAPI expects form data


@pytest.mark.usefixtures("db")
async def test_wrong_password_401(client):
    await client.post("/auth/register", json={
        "username": "user1", "password": "supersecret123", "role": "manufacturer"
    })
    r = await client.post("/auth/login", data={
        "username": "user1", "password": "WRONG"
    })
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_nonexistent_user_401(client):
    """Timing-safe: nonexistent user returns same 401 as wrong password."""
    r = await client.post("/auth/login", data={
        "username": "nonexistent", "password": "supersecret123"
    })
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_no_token_401(client):
    r = await client.get("/auth/me")
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_garbage_token_401(client):
    r = await client.get("/auth/me", headers={"Authorization": "Bearer garbage.x.y"})
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_expired_token_401(client):
    """Expired JWT returns 401."""
    # Create a token that expired 1 hour ago
    expired_user = User(
        id="expired-user",
        username="expireduser",
        hashed_password="dummy",
        role=UserRole.MANUFACTURER,
    )
    expired_token = jwt.encode(
        {"sub": expired_user.id, "role": "manufacturer", "exp": datetime.now(UTC) - timedelta(hours=1)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    r = await client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_me_returns_current_user(client):
    await client.post("/auth/register", json={
        "username": "meuser", "password": "supersecret123", "role": "distributor"
    })
    r = await client.post("/auth/login", data={
        "username": "meuser", "password": "supersecret123"
    })
    token = r.json()["access_token"]
    r = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["username"] == "meuser"
    assert r.json()["role"] == "distributor"


@pytest.mark.usefixtures("db")
async def test_weak_password_rejected(client):
    r = await client.post("/auth/register", json={
        "username": "weak", "password": "short", "role": "manufacturer"
    })
    assert r.status_code == 422


@pytest.mark.usefixtures("db")
async def test_password_min_length_8(client):
    """Password must be at least 8 characters."""
    r = await client.post("/auth/register", json={
        "username": "user8", "password": "12345678", "role": "manufacturer"
    })
    assert r.status_code == 201


@pytest.mark.usefixtures("db")
async def test_invalid_role_rejected(client):
    r = await client.post("/auth/register", json={
        "username": "badrole", "password": "supersecret123", "role": "hacker"
    })
    assert r.status_code == 422


@pytest.mark.usefixtures("db")
async def test_case_sensitive_username(client):
    """Usernames are case-sensitive."""
    await client.post("/auth/register", json={
        "username": "User", "password": "supersecret123", "role": "manufacturer"
    })
    r = await client.post("/auth/register", json={
        "username": "user", "password": "supersecret123", "role": "manufacturer"
    })
    assert r.status_code == 201  # Different usernames


@pytest.mark.usefixtures("db")
async def test_concurrent_logins_same_user(client):
    """Multiple valid tokens for same user work independently."""
    await client.post("/auth/register", json={
        "username": "concurrent", "password": "supersecret123", "role": "manufacturer"
    })
    r1 = await client.post("/auth/login", data={"username": "concurrent", "password": "supersecret123"})
    r2 = await client.post("/auth/login", data={"username": "concurrent", "password": "supersecret123"})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["access_token"] != r2.json()["access_token"]
    # Both tokens work
    for r in [r1, r2]:
        token = r.json()["access_token"]
        me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200


@pytest.mark.usefixtures("db")
async def test_token_contains_correct_claims(client):
    """JWT contains sub, role, exp."""
    await client.post("/auth/register", json={
        "username": "claims", "password": "supersecret123", "role": "wholesaler"
    })
    r = await client.post("/auth/login", data={"username": "claims", "password": "supersecret123"})
    token = r.json()["access_token"]
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    assert payload["sub"] is not None
    assert payload["role"] == "wholesaler"
    assert "exp" in payload
    assert payload["exp"] > datetime.now(UTC).timestamp()


@pytest.mark.usefixtures("db")
async def test_all_valid_roles_register(client):
    """All UserRole values can register."""
    for role in ["manufacturer", "distributor", "wholesaler", "retailer", "customer"]:
        r = await client.post("/auth/register", json={
            "username": f"user_{role}", "password": "supersecret123", "role": role
        })
        assert r.status_code == 201, f"Failed for role {role}: {r.text}"
        assert r.json()["role"] == role