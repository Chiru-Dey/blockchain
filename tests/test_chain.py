"""Blockchain service: registration, confirmation, reconciliation (mocked)."""

from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest

from blockchain.models import Product, TxStatus
from blockchain.services import chain


@pytest.mark.asyncio
async def test_register_product_on_chain_success():
    """Happy path: transaction sent, hash returned."""
    mock_tx_hash = "0x" + "a" * 64

    # Create a mock function call object that has build_transaction method
    mock_fn_call = MagicMock()
    mock_fn_call.build_transaction = AsyncMock(
        return_value={"from": "0x123", "nonce": 0}
    )

    # Create mock contract where functions.registerProduct(...) returns the mock_fn_call
    mock_contract = MagicMock()
    mock_contract.functions.registerProduct.return_value = mock_fn_call

    mock_w3 = AsyncMock()
    mock_w3.eth.get_transaction_count = AsyncMock(return_value=0)
    mock_w3.eth.estimate_gas = AsyncMock(return_value=100000)
    mock_w3.eth.get_block = AsyncMock(return_value={"baseFeePerGas": 1000000000})

    # max_priority_fee is awaited in the code - make it return a coroutine
    async def mock_max_priority_fee():
        return 1000000000

    type(mock_w3.eth).max_priority_fee = PropertyMock(
        return_value=mock_max_priority_fee()
    )
    mock_w3.eth.send_raw_transaction = AsyncMock(
        return_value=bytes.fromhex(mock_tx_hash[2:])
    )
    mock_w3.eth.account = MagicMock()
    mock_w3.eth.account.from_key = MagicMock()
    mock_w3.to_checksum_address = lambda x: x

    with (
        patch("blockchain.services.chain.w3", mock_w3),
        patch("blockchain.services.chain.contract", mock_contract),
        patch(
            "blockchain.services.chain.account",
            mock_w3.eth.account.from_key.return_value,
        ),
    ):
        tx_hash = await chain.register_product_on_chain(
            "0x" + "1" * 64, "0x" + "2" * 64
        )
        # Service returns tx_hash.hex() which is raw hex without 0x prefix
        assert tx_hash == "a" * 64


@pytest.mark.asyncio
async def test_register_product_on_chain_no_contract_raises():
    """RuntimeError if contract not configured."""
    with (
        patch("blockchain.services.chain.contract", None),
        pytest.raises(RuntimeError, match="Contract address not configured"),
    ):
        await chain.register_product_on_chain("0x" + "1" * 64, "0x" + "2" * 64)


@pytest.mark.asyncio
async def test_register_custody_event_on_chain_success():
    mock_tx_hash = "0x" + "b" * 64

    # Create a mock function call object that has build_transaction method
    mock_fn_call = MagicMock()
    mock_fn_call.build_transaction = AsyncMock(
        return_value={"from": "0x123", "nonce": 0}
    )

    # Create mock contract where functions.recordCustodyEvent(...) returns the mock_fn_call
    mock_contract = MagicMock()
    mock_contract.functions.recordCustodyEvent.return_value = mock_fn_call

    mock_w3 = AsyncMock()
    mock_w3.eth.get_transaction_count = AsyncMock(return_value=0)
    mock_w3.eth.estimate_gas = AsyncMock(return_value=100000)
    mock_w3.eth.get_block = AsyncMock(return_value={"baseFeePerGas": 1000000000})

    async def mock_max_priority_fee():
        return 1000000000

    type(mock_w3.eth).max_priority_fee = PropertyMock(
        return_value=mock_max_priority_fee()
    )
    mock_w3.eth.send_raw_transaction = AsyncMock(
        return_value=bytes.fromhex(mock_tx_hash[2:])
    )
    mock_w3.eth.account = MagicMock()
    mock_w3.eth.account.from_key = MagicMock()
    mock_w3.to_checksum_address = lambda x: x

    with (
        patch("blockchain.services.chain.w3", mock_w3),
        patch("blockchain.services.chain.contract", mock_contract),
        patch(
            "blockchain.services.chain.account",
            mock_w3.eth.account.from_key.return_value,
        ),
    ):
        tx_hash = await chain.register_custody_event_on_chain(
            "0x" + "1" * 64, "0x" + "2" * 64
        )
        assert tx_hash == "b" * 64


@pytest.mark.asyncio
async def test_confirm_transaction_success():
    """Transaction confirmed (status=1) returns True."""
    mock_w3 = AsyncMock()
    mock_w3.eth.wait_for_transaction_receipt = AsyncMock(return_value={"status": 1})

    with patch("blockchain.services.chain.w3", mock_w3):
        result = await chain.confirm_transaction("0x" + "a" * 64)
        assert result is True


@pytest.mark.asyncio
async def test_confirm_transaction_failed():
    """Transaction failed (status=0) returns False."""
    mock_w3 = AsyncMock()
    mock_w3.eth.wait_for_transaction_receipt = AsyncMock(return_value={"status": 0})

    with patch("blockchain.services.chain.w3", mock_w3):
        result = await chain.confirm_transaction("0x" + "a" * 64)
        assert result is False


@pytest.mark.asyncio
async def test_confirm_transaction_not_found():
    """TransactionNotFound returns False."""
    from web3.exceptions import TransactionNotFound

    mock_w3 = AsyncMock()
    mock_w3.eth.wait_for_transaction_receipt = AsyncMock(
        side_effect=TransactionNotFound("not found")
    )

    with patch("blockchain.services.chain.w3", mock_w3):
        result = await chain.confirm_transaction("0x" + "a" * 64)
        assert result is False


@pytest.mark.asyncio
async def test_confirm_transaction_exception():
    """Transient (network/RPC) errors are re-raised, not swallowed, so
    callers can leave the status as PENDING and retry later."""
    mock_w3 = AsyncMock()
    mock_w3.eth.wait_for_transaction_receipt = AsyncMock(
        side_effect=Exception("network error")
    )

    with (
        patch("blockchain.services.chain.w3", mock_w3),
        pytest.raises(Exception, match="network error"),
    ):
        await chain.confirm_transaction("0x" + "a" * 64)


@pytest.mark.asyncio
async def test_reconcile_pending_products_updates_status():
    """Reconciler updates PENDING products based on tx confirmation."""
    p1 = Product(
        id="p1",
        product_id_hash="0x" + "1" * 64,
        name="A",
        brand="B",
        attributes={},
        owner_id="o1",
        data_hash="0x" + "3" * 64,
        tx_hash="0x" + "a" * 64,
        tx_status=TxStatus.PENDING,
    )
    p2 = Product(
        id="p2",
        product_id_hash="0x" + "2" * 64,
        name="C",
        brand="D",
        attributes={},
        owner_id="o2",
        data_hash="0x" + "4" * 64,
        tx_hash="0x" + "b" * 64,
        tx_status=TxStatus.PENDING,
    )

    with (
        patch("blockchain.services.chain.Product.find") as mock_find,
        patch("blockchain.services.chain.confirm_transaction") as mock_confirm,
        patch(
            "blockchain.services.chain.Product.save", new_callable=AsyncMock
        ) as mock_save,
    ):
        mock_find.return_value.to_list = AsyncMock(return_value=[p1, p2])
        mock_confirm.side_effect = [True, False]

        await chain.reconcile_pending_products()

        assert p1.tx_status == TxStatus.CONFIRMED
        assert p2.tx_status == TxStatus.FAILED
        assert mock_save.call_count == 2


@pytest.mark.asyncio
async def test_reconcile_skips_confirmed_products():
    """Products already CONFIRMED/FAILED are not re-checked."""
    Product(
        id="p1",
        product_id_hash="0x" + "1" * 64,
        name="A",
        brand="B",
        attributes={},
        owner_id="o1",
        data_hash="0x" + "3" * 64,
        tx_hash="0x" + "a" * 64,
        tx_status=TxStatus.CONFIRMED,
    )

    with (
        patch("blockchain.services.chain.Product.find") as mock_find,
        patch("blockchain.services.chain.confirm_transaction") as mock_confirm,
        patch(
            "blockchain.services.chain.Product.save", new_callable=AsyncMock
        ) as mock_save,
    ):
        mock_find.return_value.to_list = AsyncMock(return_value=[])

        await chain.reconcile_pending_products()

        mock_confirm.assert_not_called()
        mock_save.assert_not_called()


@pytest.mark.asyncio
async def test_reconcile_no_contract_returns_early():
    """If no contract configured, reconciler returns early."""
    with (
        patch("blockchain.services.chain.contract", None),
        patch("blockchain.services.chain.Product.find") as mock_find,
    ):
        await chain.reconcile_pending_products()
        mock_find.assert_not_called()


@pytest.mark.asyncio
async def test_get_on_chain_product_hash_success():
    """Returns on-chain hash as hex string (without 0x prefix, matching service behavior)."""
    mock_contract = MagicMock()
    mock_fn_call = MagicMock()
    mock_fn_call.call = AsyncMock(return_value=bytes.fromhex("a" * 64))
    mock_contract.functions.getProductHash.return_value = mock_fn_call

    with patch("blockchain.services.chain.contract", mock_contract):
        result = await chain.get_on_chain_product_hash("0x" + "1" * 64)
        assert result == "a" * 64


@pytest.mark.asyncio
async def test_get_on_chain_product_hash_returns_int():
    """Handles integer return from contract (returns string of int)."""
    mock_contract = MagicMock()
    mock_fn_call = MagicMock()
    mock_fn_call.call = AsyncMock(return_value=12345)
    mock_contract.functions.getProductHash.return_value = mock_fn_call

    with patch("blockchain.services.chain.contract", mock_contract):
        result = await chain.get_on_chain_product_hash("0x" + "1" * 64)
        assert result == "12345"


@pytest.mark.asyncio
async def test_get_on_chain_product_hash_no_contract():
    """Returns None if contract not configured."""
    with patch("blockchain.services.chain.contract", None):
        result = await chain.get_on_chain_product_hash("0x" + "1" * 64)
        assert result is None


@pytest.mark.asyncio
async def test_get_on_chain_product_hash_exception():
    """Returns None on any exception."""
    mock_contract = MagicMock()
    mock_fn_call = MagicMock()
    mock_fn_call.call = AsyncMock(side_effect=Exception("rpc error"))
    mock_contract.functions.getProductHash.return_value = mock_fn_call

    with patch("blockchain.services.chain.contract", mock_contract):
        result = await chain.get_on_chain_product_hash("0x" + "1" * 64)
        assert result is None
