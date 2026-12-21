"""Unit tests for fraud detection rules — no HTTP, pure logic."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from blockchain.services.fraud import evaluate_fraud


class MockProduct:
    """Lightweight mock matching Product interface used by evaluate_fraud."""

    def __init__(
        self, id, name, brand, attributes, owner_id, data_hash, product_id_hash
    ):
        self.id = id
        self.product_id = id
        self.name = name
        self.brand = brand
        self.attributes = attributes
        self.owner_id = owner_id
        self.data_hash = data_hash
        self.product_id_hash = product_id_hash


class MockCustodyEvent:
    def __init__(self, product_id, action, created_at):
        self.product_id = product_id
        self.action = action
        self.created_at = created_at


class MockScanLog:
    def __init__(self, product_id, ip, location, created_at):
        self.product_id = product_id
        self.ip = ip
        self.location = location
        self.created_at = created_at


# Mock classes that replace the real classes in the fraud service module
class MockCustodyEventClass:
    """Mock class that replaces CustodyEvent in the fraud service module."""

    product_id = MagicMock()  # Class attribute for query building

    def __init__(self, return_event=None, events_list=None):
        self.return_event = return_event
        self.events_list = events_list or []

    def find(self, *args, **kwargs):
        query_mock = MagicMock()
        query_mock.sort = MagicMock(return_value=query_mock)
        query_mock.first_or_none = AsyncMock(return_value=self.return_event)
        return query_mock


class MockScanLogClass:
    """Mock class that replaces ScanLog in the fraud service module."""

    product_id = MagicMock()
    created_at = MagicMock()

    def __init__(self, scans_list=None):
        self.scans_list = scans_list or []

    def find(self, *args, **kwargs):
        query_mock = MagicMock()
        query_mock.sort = MagicMock(return_value=query_mock)
        query_mock.to_list = AsyncMock(return_value=self.scans_list)
        return query_mock


@pytest.fixture
def sample_product():
    """Create a sample product mock."""
    return MockProduct(
        id="prod-123",
        name="Paracetamol 500mg",
        brand="Acme Pharma",
        attributes={"batch": "B-2026-11"},
        owner_id="mfg-1",
        data_hash="0x" + "a" * 64,
        product_id_hash="0x" + "b" * 64,
    )


# --- Rule 1: HASH_MISMATCH ---


@pytest.mark.asyncio
async def test_hash_mismatch_tampered(sample_product):
    """DB hash != on-chain hash -> TAMPERED."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(sample_product, on_chain_hash="0x" + "b" * 64)
        assert result["status"] == "TAMPERED"
        assert "HASH_MISMATCH" in result["flags"]


@pytest.mark.asyncio
async def test_hash_match_genuine(sample_product):
    """DB hash == on-chain hash -> GENUINE (if no other flags)."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert result["status"] == "GENUINE"
        assert "HASH_MISMATCH" not in result["flags"]


@pytest.mark.asyncio
async def test_no_on_chain_hash_unknown(sample_product):
    """No on-chain hash -> UNKNOWN."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(sample_product, on_chain_hash=None)
        assert result["status"] == "UNKNOWN"
        assert result["chain_verified"] is False


# --- Rule 2: OUT_OF_ORDER_CUSTODY ---


@pytest.mark.asyncio
async def test_no_custody_history_suspicious(sample_product):
    """No custody events -> NO_CUSTODY_HISTORY + SUSPICIOUS."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(None),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "NO_CUSTODY_HISTORY" in result["flags"]
        assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_last_event_not_received_or_sold_suspicious(sample_product):
    """Last event is SHIPPED (not RECEIVED/SOLD) -> PREMATURE_SCAN + SUSPICIOUS."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "SHIPPED", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "PREMATURE_SCAN" in result["flags"]
        assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_last_event_received_ok(sample_product):
    """Last event is RECEIVED -> no custody flag."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "PREMATURE_SCAN" not in result["flags"]
        assert "NO_CUSTODY_HISTORY" not in result["flags"]


@pytest.mark.asyncio
async def test_last_event_sold_ok(sample_product):
    """Last event is SOLD -> no custody flag."""
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "SOLD", datetime.now(UTC))
            ),
            "ScanLog": MagicMock(
                find=MagicMock(
                    return_value=MagicMock(
                        sort=MagicMock(
                            return_value=MagicMock(to_list=AsyncMock(return_value=[]))
                        )
                    )
                )
            ),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "PREMATURE_SCAN" not in result["flags"]


# --- Rule 3: CLONED_QR ---


@pytest.mark.asyncio
async def test_cloned_qr_many_scans_suspicious(sample_product):
    """>4 scans in 1hr -> CLONED_QR + SUSPICIOUS."""
    now = datetime.now(UTC)
    [
        type(
            "Scan",
            (),
            {
                "product_id": sample_product.id,
                "ip": f"192.168.1.{i}",
                "location": "Location A",
                "created_at": now - timedelta(minutes=10),
            },
        )()
        for i in range(5)
    ]
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", datetime.now(UTC))
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": f"192.168.1.{i}",
                                                    "location": "Location A",
                                                    "created_at": now
                                                    - timedelta(minutes=10),
                                                },
                                            )()
                                            for i in range(5)
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "CLONED_QR" in result["flags"]
        assert result["status"] == "SUSPICIOUS"
        assert result["scan_count_last_hour"] == 5


@pytest.mark.asyncio
async def test_cloned_qr_many_unique_ips_suspicious(sample_product):
    """>3 unique IPs in 1hr -> CLONED_QR + SUSPICIOUS."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": f"10.0.0.{i}",
                                                    "location": "Location A",
                                                    "created_at": now
                                                    - timedelta(minutes=10),
                                                },
                                            )()
                                            for i in range(4)
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "CLONED_QR" in result["flags"]
        assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_normal_scan_volume_ok(sample_product):
    """<=4 scans, <=3 unique IPs -> no CLONED_QR."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "Location A",
                                                    "created_at": now
                                                    - timedelta(minutes=10),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "Location A",
                                                    "created_at": now
                                                    - timedelta(minutes=5),
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "CLONED_QR" not in result["flags"]


# --- Rule 4: IMPOSSIBLE_GEO_JUMP ---


@pytest.mark.asyncio
async def test_impossible_geo_jump_suspicious(sample_product):
    """Two scans different locations <10min apart -> IMPOSSIBLE_GEO_JUMP + SUSPICIOUS."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now
                                                    - timedelta(minutes=5),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "London",
                                                    "created_at": now,
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]
        assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_geo_jump_over_10min_ok(sample_product):
    """Two scans different locations >10min apart -> no flag."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now
                                                    - timedelta(minutes=15),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "London",
                                                    "created_at": now,
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "IMPOSSIBLE_GEO_JUMP" not in result["flags"]


@pytest.mark.asyncio
async def test_same_location_ok(sample_product):
    """Same location -> no geo jump."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now
                                                    - timedelta(minutes=5),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now,
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert "IMPOSSIBLE_GEO_JUMP" not in result["flags"]


# --- Combined / Priority ---


@pytest.mark.asyncio
async def test_tampered_overrides_suspicious(sample_product):
    """HASH_MISMATCH -> TAMPERED even if other SUSPICIOUS flags present."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now
                                                    - timedelta(minutes=5),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "London",
                                                    "created_at": now,
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash="0x" + "b" * 64
        )  # mismatch
        assert result["status"] == "TAMPERED"
        assert "HASH_MISMATCH" in result["flags"]
        assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]


@pytest.mark.asyncio
async def test_suspicious_over_genuine(sample_product):
    """Any SUSPICIOUS flag overrides GENUINE."""
    now = datetime.now(UTC)
    with patch.dict(
        "blockchain.services.fraud.__dict__",
        {
            "CustodyEvent": MockCustodyEventClass(
                MockCustodyEvent(sample_product.id, "RECEIVED", now)
            ),
            "ScanLog": type(
                "ScanLog",
                (),
                {
                    "product_id": MagicMock(),
                    "created_at": MagicMock(),
                    "find": MagicMock(
                        return_value=MagicMock(
                            sort=MagicMock(
                                return_value=MagicMock(
                                    to_list=AsyncMock(
                                        return_value=[
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "New York",
                                                    "created_at": now
                                                    - timedelta(minutes=5),
                                                },
                                            )(),
                                            type(
                                                "Scan",
                                                (),
                                                {
                                                    "product_id": sample_product.id,
                                                    "ip": "192.168.1.1",
                                                    "location": "London",
                                                    "created_at": now,
                                                },
                                            )(),
                                        ]
                                    )
                                )
                            )
                        )
                    ),
                },
            )(),
        },
    ):
        result = await evaluate_fraud(
            sample_product, on_chain_hash=sample_product.data_hash
        )
        assert result["status"] == "SUSPICIOUS"
        assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]
