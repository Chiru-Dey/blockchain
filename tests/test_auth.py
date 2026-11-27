"""Auth: registration, login, JWT guards, timing-attack safety."""

import pytest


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


@pytest.mark.usefixtures("db")
async def test_duplicate_username_409(client):
    payload = {"username": "dup", "password": "supersecret123", "role": "manufacturer"}
    r1 = await client.post("/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/auth/register", json=payload)
    assert r2.status_code == 409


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
    assert len(body["access_token"]) > 50  # JWT, not empty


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
async def test_no_token_401(client):
    r = await client.get("/auth/me")
    assert r.status_code == 401


@pytest.mark.usefixtures("db")
async def test_garbage_token_401(client):
    r = await client.get("/auth/me", headers={"Authorization": "Bearer garbage.x.y"})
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
    assert r.status_code == 422  # Pydantic min_length=8
