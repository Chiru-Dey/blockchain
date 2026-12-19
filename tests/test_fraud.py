"""Unit tests for fraud detection rules — no HTTP, pure logic."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from blockchain.models import CustodyAction, Product, ScanLog, TxStatus
from blockchain.services.fraud import evaluate_fraud


class MockProduct:
    """Lightweight mock matching Product interface used by evaluate_fraud."""
    def __init__(self, id, name, brand, attributes, owner_id, data_hash, product_id_hash):
        self.id = id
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


@pytest.fixture
def sample_product():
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
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, datetime.now(UTC)
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash="0x" + "b" * 64)
    assert result["status"] == "TAMPERED"
    assert "HASH_MISMATCH" in result["flags"]


@pytest.mark.asyncio
async def test_hash_match_genuine(sample_product):
    """DB hash == on-chain hash -> GENUINE (if no other flags)."""
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, datetime.now(UTC)
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert result["status"] == "GENUINE"
    assert "HASH_MISMATCH" not in result["flags"]


@pytest.mark.asyncio
async def test_no_on_chain_hash_unknown(sample_product):
    """No on-chain hash -> UNKNOWN."""
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, datetime.now(UTC)
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=None)
    assert result["status"] == "UNKNOWN"
    assert result["chain_verified"] is False


# --- Rule 2: OUT_OF_ORDER_CUSTODY ---

@pytest.mark.asyncio
async def test_no_custody_history_suspicious(sample_product):
    """No custody events -> NO_CUSTODY_HISTORY + SUSPICIOUS."""
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=None)
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "NO_CUSTODY_HISTORY" in result["flags"]
    assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_last_event_not_received_or_sold_suspicious(sample_product):
    """Last event is SHIPPED (not RECEIVED/SOLD) -> PREMATURE_SCAN + SUSPICIOUS."""
    mock_event = MockCustodyEvent(
        product_id=sample_product.id,
        action=CustodyAction.SHIPPED,
        created_at=datetime.now(UTC)
    )
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=mock_event)
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "PREMATURE_SCAN" in result["flags"]
    assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_last_event_received_ok(sample_product):
    """Last event is RECEIVED -> no custody flag."""
    mock_event = MockCustodyEvent(
        product_id=sample_product.id,
        action=CustodyAction.RECEIVED,
        created_at=datetime.now(UTC)
    )
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=mock_event)
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "PREMATURE_SCAN" not in result["flags"]
    assert "NO_CUSTODY_HISTORY" not in result["flags"]


@pytest.mark.asyncio
async def test_last_event_sold_ok(sample_product):
    """Last event is SOLD -> no custody flag."""
    mock_event = MockCustodyEvent(
        product_id=sample_product.id,
        action=CustodyAction.SOLD,
        created_at=datetime.now(UTC)
    )
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=mock_event)
        mock_scans.return_value.to_list = AsyncMock(return_value=[])
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "PREMATURE_SCAN" not in result["flags"]


# --- Rule 3: CLONED_QR ---

@pytest.mark.asyncio
async def test_cloned_qr_many_scans_suspicious(sample_product):
    """ >4 scans in 1hr -> CLONED_QR + SUSPICIOUS."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, f"192.168.1.{i}", "Location A", now - timedelta(minutes=10))
        for i in range(5)
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "CLONED_QR" in result["flags"]
    assert result["status"] == "SUSPICIOUS"
    assert result["scan_count_last_hour"] == 5


@pytest.mark.asyncio
async def test_cloned_qr_many_unique_ips_suspicious(sample_product):
    """ >3 unique IPs in 1hr -> CLONED_QR + SUSPICIOUS."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, f"10.0.0.{i}", "Location A", now - timedelta(minutes=10))
        for i in range(4)
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "CLONED_QR" in result["flags"]
    assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_normal_scan_volume_ok(sample_product):
    """ <=4 scans, <=3 unique IPs -> no CLONED_QR."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "Location A", now - timedelta(minutes=10)),
        MockScanLog(sample_product.id, "192.168.1.1", "Location A", now - timedelta(minutes=5)),
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "CLONED_QR" not in result["flags"]


# --- Rule 4: IMPOSSIBLE_GEO_JUMP ---

@pytest.mark.asyncio
async def test_impossible_geo_jump_suspicious(sample_product):
    """Two scans different locations <10min apart -> IMPOSSIBLE_GEO_JUMP + SUSPICIOUS."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now - timedelta(minutes=5)),
        MockScanLog(sample_product.id, "192.168.1.1", "London", now),
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]
    assert result["status"] == "SUSPICIOUS"


@pytest.mark.asyncio
async def test_geo_jump_over_10min_ok(sample_product):
    """Two scans different locations >10min apart -> no flag."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now - timedelta(minutes=15)),
        MockScanLog(sample_product.id, "192.168.1.1", "London", now),
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "IMPOSSIBLE_GEO_JUMP" not in result["flags"]


@pytest.mark.asyncio
async def test_same_location_ok(sample_product):
    """Same location -> no geo jump."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now - timedelta(minutes=5)),
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now),
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert "IMPOSSIBLE_GEO_JUMP" not in result["flags"]


# --- Combined / Priority ---

@pytest.mark.asyncio
async def test_tampered_overrides_suspicious(sample_product):
    """HASH_MISMATCH -> TAMPERED even if other SUSPICIOUS flags present."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now - timedelta(minutes=5)),
        MockScanLog(sample_product.id, "192.168.1.1", "London", now),  # geo jump
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash="0x" + "b" * 64)  # mismatch
    assert result["status"] == "TAMPERED"
    assert "HASH_MISMATCH" in result["flags"]
    assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]


@pytest.mark.asyncio
async def test_suspicious_over_genuine(sample_product):
    """Any SUSPICIOUS flag overrides GENUINE."""
    now = datetime.now(UTC)
    scans = [
        MockScanLog(sample_product.id, "192.168.1.1", "New York", now - timedelta(minutes=5)),
        MockScanLog(sample_product.id, "192.168.1.1", "London", now),
    ]
    with patch("blockchain.services.fraud.CustodyEvent.find") as mock_custody, \
         patch("blockchain.services.fraud.ScanLog.find") as mock_scans:
        mock_custody.return_value.sort.return_value.first_or_none = AsyncMock(return_value=MockCustodyEvent(
            sample_product.id, CustodyAction.RECEIVED, now
        ))
        mock_scans.return_value.to_list = AsyncMock(return_value=scans)
        result = await evaluate_fraud(sample_product, on_chain_hash=sample_product.data_hash)
    assert result["status"] == "SUSPICIOUS"
    assert "IMPOSSIBLE_GEO_JUMP" in result["flags"]