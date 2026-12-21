"""Test fixtures.

Strategy:
- Read MONGO_URI from .env (same as the app). Never hardcode localhost.
- Use a separate test DB so we don't pollute your real data.
- Function-scoped fixtures so each test gets its own event loop.
- Wipe collections before each test for isolation.
"""

import os

# Disable rate limiting during tests (all tests share one test-client IP).
os.environ.setdefault("TESTING", "true")

import uuid
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from pymongo import AsyncMongoClient

# Load .env from project root BEFORE importing any blockchain module.
# This must happen first so Settings() picks up the real Atlas URI.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from beanie import init_beanie

from blockchain.config import settings
from blockchain.main import app
from blockchain.models import CustodyEvent, Product, RevokedToken, ScanLog, User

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
        document_models=[User, Product, CustodyEvent, ScanLog, RevokedToken],
    )
    yield
    # Drop the test DB after the test so state never leaks.
    await mongo_client.drop_database(TEST_DB_NAME)


@pytest.fixture
async def client(db) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client. Depends on `db` so Beanie is initialized first.

    Override the app's database connection to use the test database.
    """
    # Store original init_db/close_db

    # Create a test client for the test database
    test_client = AsyncMongoClient(settings.mongo_uri, maxPoolSize=10)

    async def test_init_db():
        from blockchain.models import CustodyEvent, Product, ScanLog, User

        global db_client
        db_client = test_client
        await init_beanie(
            database=test_client[TEST_DB_NAME],
            document_models=[User, Product, CustodyEvent, ScanLog, RevokedToken],
        )

    async def test_close_db():
        global db_client
        if db_client is not None:
            db_client.close()
        await test_client.close()

    # Monkey-patch the db module
    import blockchain.db as db_module

    original_init = db_module.init_db
    original_close = db_module.close_db
    db_module.init_db = test_init_db
    db_module.close_db = test_close_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    # Restore original functions
    db_module.init_db = original_init
    db_module.close_db = original_close


def _unique_username(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


async def _register_and_login(
    client: AsyncClient, username: str, password: str, role: str
):
    r = await client.post(
        "/auth/register",
        json={
            "username": username,
            "password": password,
            "role": role,
        },
    )
    assert r.status_code == 201, r.text
    register_data = r.json()  # Contains id, username, role
    r = await client.post(
        "/auth/login",
        data={
            "username": username,
            "password": password,
        },
    )
    assert r.status_code == 200, r.text
    # Login sets the httpOnly cookie; return the token so tests can switch
    # between users by setting the cookie explicitly.
    token = r.cookies.get("access_token")
    assert token is not None, "Login did not set access_token cookie"
    return register_data, token


async def authed(client: AsyncClient, token: str | None) -> None:
    """Set the httpOnly auth cookie on the shared test client.

    Call this before each request to switch the authenticated user.
    """
    if token is not None:
        client.cookies.set("access_token", token)
    else:
        client.cookies.set("access_token", "")


@pytest.fixture
async def manufacturer(client: AsyncClient, db):
    """Register + login a manufacturer. Returns (user_dict, auth_headers)."""
    return await _register_and_login(
        client, _unique_username("mfg"), "supersecret123", "manufacturer"
    )


@pytest.fixture
async def distributor(client: AsyncClient, db):
    """Register + login a distributor. Returns (user_dict, auth_headers)."""
    return await _register_and_login(
        client, _unique_username("dist"), "supersecret123", "distributor"
    )


@pytest.fixture
async def wholesaler(client: AsyncClient, db):
    return await _register_and_login(
        client, _unique_username("ws"), "supersecret123", "wholesaler"
    )


@pytest.fixture
async def retailer(client: AsyncClient, db):
    return await _register_and_login(
        client, _unique_username("ret"), "supersecret123", "retailer"
    )


@pytest.fixture
async def customer(client: AsyncClient, db):
    return await _register_and_login(
        client, _unique_username("cust"), "supersecret123", "customer"
    )
