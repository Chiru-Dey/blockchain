"""Public verify endpoint: fraud flags, scan logging, pagination, chain verification."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from blockchain.models import CustodyAction, CustodyEvent, ScanLog, TxStatus


async def authed(client, token):
    """Set the httpOnly auth cookie on the shared test client."""
    if token:
        client.cookies.set("access_token", token)
    else:
        client.cookies.set("access_token", "")


class UnifiedCustodyEventMock:
    """Mock that handles both fraud service queries and history pagination."""

    def __init__(self, fraud_return_event, history_events_list):
        self.fraud_return_event = fraud_return_event
        self.history_events_list = history_events_list

    def find(self, *args, **kwargs):
        # Detect which query pattern by checking the sort argument
        # Fraud service: sort("-created_at") then first_or_none()
        # History: sort("created_at") then skip().limit().to_list()

        query_mock = MagicMock()

        def sort_side_effect(*sort_args, **sort_kwargs):
            sort_mock = MagicMock()
            sort_arg = sort_args[0] if sort_args else ""

            if sort_arg == "-created_at":
                # Fraud service pattern: sort("-created_at").first_or_none()
                sort_mock.first_or_none = AsyncMock(
                    return_value=self.fraud_return_event
                )
                return sort_mock
            elif sort_arg == "created_at":
                # History pattern: sort("created_at").skip().limit().to_list()
                skip_mock = MagicMock()
                limit_mock = MagicMock()
                to_list_mock = AsyncMock(return_value=self.history_events_list)
                limit_mock.to_list = to_list_mock
                skip_mock.limit.return_value = limit_mock
                sort_mock.skip.return_value = skip_mock
                return sort_mock
            else:
                # Default
                sort_mock.first_or_none = AsyncMock(
                    return_value=self.fraud_return_event
                )
                return sort_mock

        query_mock = MagicMock()
        query_mock.sort = MagicMock(side_effect=sort_side_effect)
        query_mock.first_or_none = AsyncMock(return_value=self.fraud_return_event)
        query_mock.skip = MagicMock(return_value=query_mock)
        query_mock.limit = MagicMock(return_value=query_mock)
        query_mock.to_list = AsyncMock(return_value=self.history_events_list)
        return query_mock


@pytest.mark.usefixtures("db")
async def test_verify_product_not_found(client):
    r = await client.get("/verify/nonexistent-id")
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer")
async def test_verify_genuine_product(client, manufacturer):
    """Happy path: product exists, hash matches, custody complete, no fraud flags."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products",
        json={"name": "Drug A", "brand": "Acme", "attributes": {"batch": "B1"}},
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    # Create a RECEIVED custody event for the product
    from blockchain.services.hashing import canonical_hash

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="mfg",
        actor_role="manufacturer",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        # Patch the model-level CustodyEvent.find to handle both fraud and history queries
        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "GENUINE"
    assert data["chain_verified"] is True
    assert data["flags"] == []
    assert "product" in data
    assert data["product"]["id"] == pid


@pytest.mark.usefixtures("manufacturer")
async def test_verify_tampered_hash_mismatch(client, manufacturer):
    """Hash mismatch -> TAMPERED."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug B", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="mfg",
        actor_role="manufacturer",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = "0x" + "d" * 64

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "TAMPERED"
    assert "HASH_MISMATCH" in data["flags"]
    assert data["chain_verified"] is True


@pytest.mark.usefixtures("manufacturer")
async def test_verify_no_chain_data_unknown(client, manufacturer):
    """No contract/chain data -> UNKNOWN."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug C", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="mfg",
        actor_role="manufacturer",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = None

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "UNKNOWN"
    assert data["chain_verified"] is False


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_verify_cloned_qr_flag(client, manufacturer, distributor):
    """Multiple scans from different IPs in short time -> CLONED_QR."""
    _, mfg_token = manufacturer
    _dist_user, dist_token = distributor
    await authed(client, mfg_token)
    r = await client.post(
        "/products", json={"name": "Drug D", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    now = datetime.now(UTC)
    for i in range(5):
        await ScanLog(
            product_id=pid,
            ip=f"192.168.1.{i}",
            user_agent="test-agent",
            location="Store",
            created_at=now,
        ).insert()

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="dist",
        actor_role="distributor",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "distributor",
                "location": "Warehouse",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": now,
            },
        )()

        # The verify endpoint logs a scan, so total scans = 5 (inserted) + 1 (verify) = 6
        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "SUSPICIOUS"
    assert "CLONED_QR" in data["flags"]
    assert data["scan_count_last_hour"] == 6


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_verify_impossible_geo_jump(client, manufacturer, distributor):
    """Two scans far apart in <10min -> IMPOSSIBLE_GEO_JUMP."""
    _, mfg_token = manufacturer
    _dist_user, dist_token = distributor
    await authed(client, mfg_token)
    r = await client.post(
        "/products", json={"name": "Drug E", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    now = datetime.now(UTC)
    await ScanLog(
        product_id=pid, ip="1.1.1.1", location="New York", created_at=now
    ).insert()
    await ScanLog(
        product_id=pid, ip="1.1.1.1", location="London", created_at=now
    ).insert()

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="dist",
        actor_role="distributor",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "distributor",
                "location": "Warehouse",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": now,
            },
        )()

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "SUSPICIOUS"
    assert "IMPOSSIBLE_GEO_JUMP" in data["flags"]


@pytest.mark.usefixtures("manufacturer")
async def test_verify_no_custody_history_flag(client, manufacturer):
    """Product with no custody events -> NO_CUSTODY_HISTORY."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug F", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(None, []).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "SUSPICIOUS"
    assert "NO_CUSTODY_HISTORY" in data["flags"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_verify_premature_scan_flag(client, manufacturer, distributor):
    """Last custody event is SHIPPED (not RECEIVED) -> PREMATURE_SCAN."""
    _, mfg_token = manufacturer
    _dist_user, dist_token = distributor
    await authed(client, mfg_token)
    r = await client.post(
        "/products", json={"name": "Drug G", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.SHIPPED,
        actor_id="mfg",
        actor_role="manufacturer",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "SHIPPED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        # The fraud service will query the real database and find the SHIPPED event
        # We need the mock to return the SHIPPED event for the fraud service query
        shipped_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.SHIPPED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(shipped_event, []).find,
        ):
            r = await client.get(f"/verify/{pid}")

    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "SUSPICIOUS"
    assert "PREMATURE_SCAN" in data["flags"]


@pytest.mark.usefixtures("manufacturer")
async def test_verify_logs_scan(client, manufacturer):
    """Verify endpoint creates ScanLog entry."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug H", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    await CustodyEvent(
        product_id=pid,
        action=CustodyAction.RECEIVED,
        actor_id="mfg",
        actor_role="manufacturer",
        event_hash=canonical_hash(
            {"event_id": "e1", "product_id": pid, "action": "RECEIVED"}
        ),
        tx_status=TxStatus.CONFIRMED,
    ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e1",
                "action": CustodyAction.RECEIVED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        with patch(
            "blockchain.models.CustodyEvent.find",
            UnifiedCustodyEventMock(fraud_event, [fraud_event]).find,
        ):
            await client.get(f"/verify/{pid}")

    from blockchain.models import ScanLog

    scans = await ScanLog.find(ScanLog.product_id == pid).to_list()
    assert len(scans) == 1
    assert scans[0].result == "genuine"
    # httpx test client IP is 127.0.0.1
    assert scans[0].ip == "127.0.0.1"


@pytest.mark.usefixtures("manufacturer")
async def test_verify_pagination(client, manufacturer):
    """History pagination works."""
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug I", "brand": "Acme"}
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    from blockchain.services.hashing import canonical_hash

    for i in range(3):
        await CustodyEvent(
            product_id=pid,
            action=CustodyAction.SHIPPED if i % 2 == 0 else CustodyAction.RECEIVED,
            actor_id="mfg",
            actor_role="manufacturer",
            event_hash=canonical_hash({"event_id": f"e{i}", "product_id": pid}),
            tx_status=TxStatus.CONFIRMED,
        ).insert()

    with patch(
        "blockchain.routers.verify.chain.get_on_chain_product_hash"
    ) as mock_chain:
        mock_chain.return_value = r.json()["data_hash"]

        fraud_event = type(
            "Event",
            (),
            {
                "id": "e3",
                "action": CustodyAction.RECEIVED,
                "actor_role": "manufacturer",
                "location": "Factory",
                "notes": None,
                "tx_status": TxStatus.CONFIRMED,
                "created_at": datetime.now(UTC),
            },
        )()

        events = [
            type(
                "Event",
                (),
                {
                    "id": f"e{i}",
                    "action": CustodyAction.SHIPPED
                    if i % 2 == 0
                    else CustodyAction.RECEIVED,
                    "actor_role": "manufacturer",
                    "location": "Loc",
                    "notes": None,
                    "tx_status": TxStatus.CONFIRMED,
                    "created_at": datetime.now(UTC),
                },
            )()
            for i in range(3)
        ]

        # Use UnifiedCustodyEventMock for fraud service, and separate mock for history pagination
        # We need to patch at the model level for the fraud service, and router level for history
        # But we can't easily distinguish, so let's use a counter for history calls
        call_count = {"count": 0}

        def make_find_side_effect(*args, **kwargs):
            # The fraud service calls find() with a filter, then .sort("-created_at").first_or_none()
            # The history endpoint calls find() then .sort("created_at").skip().limit().to_list()
            # We can't know which is which at find() time, so we return a mock that handles both
            query_mock = MagicMock()

            def sort_side_effect(*sort_args, **sort_kwargs):
                sort_mock = MagicMock()
                sort_arg = sort_args[0] if sort_args else ""

                if sort_arg == "-created_at":
                    # Fraud service pattern
                    sort_mock.first_or_none = AsyncMock(return_value=fraud_event)
                    return sort_mock
                elif sort_arg == "created_at":
                    # History pagination pattern
                    call_count["count"] = call_count.get("count", 0) + 1
                    if call_count["count"] == 1:
                        events_slice = events[:2]
                    elif call_count["count"] == 2:
                        events_slice = events[1:3]
                    else:
                        events_slice = events[2:]

                    skip_mock = MagicMock()
                    limit_mock = MagicMock()
                    to_list_mock = AsyncMock(return_value=events_slice)
                    limit_mock.to_list = to_list_mock
                    skip_mock.limit.return_value = limit_mock
                    sort_mock.skip.return_value = skip_mock
                    return sort_mock
                else:
                    sort_mock.first_or_none = AsyncMock(return_value=fraud_event)
                    return sort_mock

            query_mock.sort = MagicMock(side_effect=sort_side_effect)
            query_mock.first_or_none = AsyncMock(return_value=fraud_event)
            query_mock.skip = MagicMock(return_value=query_mock)
            query_mock.limit = MagicMock(return_value=query_mock)
            query_mock.to_list = AsyncMock(return_value=[])
            return query_mock

        with patch(
            "blockchain.models.CustodyEvent.find", side_effect=make_find_side_effect
        ):
            r1 = await client.get(f"/verify/{pid}?page=1&page_size=1")
            r2 = await client.get(f"/verify/{pid}?page=2&page_size=1")
            r3 = await client.get(f"/verify/{pid}?page=3&page_size=1")

    assert r1.json()["pagination"]["has_more"] is True
    assert r2.json()["pagination"]["has_more"] is True
    assert r3.json()["pagination"]["has_more"] is False
    assert len(r1.json()["history"]) == 1
    assert len(r2.json()["history"]) == 1
    assert len(r3.json()["history"]) == 1
