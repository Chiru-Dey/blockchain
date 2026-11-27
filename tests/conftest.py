"""Test fixtures.

Strategy:
- Read MONGO_URI from .env (same as the app). Never hardcode localhost.
- Use a separate test DB so we don't pollute your real data.
- Function-scoped fixtures so each test gets its own event loop.
- Wipe collections before each test for isolation.
"""

import os
from pathlib import Path
from typing import AsyncGenerator

import pytest
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from pymongo import AsyncMongoClient

# Load .env from project root BEFORE importing any blockchain module.
# This must happen first so Settings() picks up the real Atlas URI.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from beanie import init_beanie  # noqa: E402

from blockchain.config import settings  # noqa: E402
from blockchain.main import app  # noqa: E402
from blockchain.models import CustodyEvent, Product, ScanLog, User  # noqa: E402

# Override DB name for tests — keeps real data untouched.
TEST_DB_NAME = "test_supply_chain"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def mongo_client() -> AsyncGenerator[AsyncMongoClient, None]:
    """Fresh client per test, bound to this test's event loop."""
    client = AsyncMongoClient(settings.mongo_uri, maxPoolSize=10)
    yield client
    await client.close()

@pytest.fixture
async def db(mongo_client: AsyncMongoClient) -> AsyncGenerator:
    """Initialize Beanie against the test DB, wipe before each test."""
    await init_beanie(
        database=mongo_client[TEST_DB_NAME],
        document_models=[User, Product, CustodyEvent, ScanLog],
    )
    yield
    # Drop the test DB after the test so state never leaks.
    await mongo_client.drop_database(TEST_DB_NAME)


@pytest.fixture
async def client(db) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client. Depends on `db` so Beanie is initialized first."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def manufacturer(client: AsyncClient, db):
    """Register + login a manufacturer. Returns (user_dict, auth_headers)."""
    r = await client.post("/auth/register", json={
        "username": "mfg_test",
        "password": "supersecret123",
        "role": "manufacturer",
    })
    assert r.status_code == 201, r.text
    r = await client.post("/auth/login", data={
        "username": "mfg_test",
        "password": "supersecret123",
    })
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return r.json(), {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def distributor(client: AsyncClient, db):
    r = await client.post("/auth/register", json={
        "username": "dist_test",
        "password": "supersecret123",
        "role": "distributor",
    })
    assert r.status_code == 201
    r = await client.post("/auth/login", data={
        "username": "dist_test",
        "password": "supersecret123",
    })
    return r.json(), {"Authorization": f"Bearer {r.json()['access_token']}"}