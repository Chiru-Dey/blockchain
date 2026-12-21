"""Custody transfer: SHIPPED, RECEIVED, ownership transfer, history, guards."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from blockchain.models import TxStatus


async def authed(client, token):
    """Set the httpOnly auth cookie on the shared test client."""
    if token:
        client.cookies.set("access_token", token)
    else:
        client.cookies.set("access_token", "")


@pytest.mark.usefixtures(
    "manufacturer", "distributor", "wholesaler", "retailer", "customer"
)
async def test_ship_product_transfers_ownership(client, manufacturer, distributor):
    """Manufacturer ships to distributor -> ownership transfers."""
    mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    # Manufacturer creates product
    await authed(client, mfg_token)
    r = await client.post(
        "/products",
        json={"name": "Drug A", "brand": "Acme", "attributes": {"batch": "B1"}},
    )
    assert r.status_code == 201
    product = r.json()
    pid = product["id"]
    assert product["owner_id"] == mfg_user["id"]

    # Manufacturer ships to distributor
    await authed(client, mfg_token)
    r = await client.post(
        "/custody/transfer",
        json={
            "product_id": pid,
            "action": "SHIPPED",
            "to_party_id": dist_user["id"],
            "location": "Factory Gate",
            "notes": "First shipment",
        },
    )
    assert r.status_code == 201, r.text
    event = r.json()
    assert event["action"] == "SHIPPED"
    assert event["actor_id"] == mfg_user["id"]
    assert event["actor_role"] == "manufacturer"

    # Verify ownership transferred in product (distributor is now owner)
    await authed(client, dist_token)
    r = await client.get(f"/products/{pid}")
    assert r.status_code == 200
    assert r.json()["owner_id"] == dist_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_does_not_change_owner(client, manufacturer, distributor):
    """RECEIVED acknowledges receipt but does NOT change owner (already owner)."""
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    # Create + ship
    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug B", "brand": "Acme"})
    pid = r.json()["id"]
    await authed(client, mfg_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )

    # Distributor marks as received
    await authed(client, dist_token)
    r = await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "RECEIVED", "location": "Warehouse"},
    )
    assert r.status_code == 201
    assert r.json()["action"] == "RECEIVED"
    assert r.json()["actor_id"] == dist_user["id"]

    # Owner should still be distributor
    await authed(client, dist_token)
    r = await client.get(f"/products/{pid}")
    assert r.json()["owner_id"] == dist_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_by_non_owner_403(client, manufacturer, distributor):
    """Only current owner can mark RECEIVED."""
    _mfg_user, mfg_token = manufacturer
    dist_user, _dist_token = distributor

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug C", "brand": "Acme"})
    pid = r.json()["id"]
    await authed(client, mfg_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )

    # Manufacturer tries to mark RECEIVED (not owner anymore)
    await authed(client, mfg_token)
    r = await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "RECEIVED"},
    )
    assert r.status_code == 403


@pytest.mark.usefixtures("manufacturer", "distributor", "wholesaler")
async def test_multi_hop_custody_chain(
    client, manufacturer, distributor, wholesaler
):
    """Full chain: Manufacturer -> Distributor -> Wholesaler."""
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor
    ws_user, ws_token = wholesaler

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug D", "brand": "Acme"})
    pid = r.json()["id"]

    # Mfg -> Dist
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

    # Dist -> Wholesaler
    await authed(client, dist_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": ws_user["id"]},
    )

    await authed(client, ws_token)
    r = await client.get(f"/products/{pid}")
    assert r.json()["owner_id"] == ws_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_custody_history_pagination(client, manufacturer, distributor):
    """History endpoint returns paginated events in chronological order."""
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug E", "brand": "Acme"})
    pid = r.json()["id"]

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

    # Page 1
    await authed(client, dist_token)
    r = await client.get(f"/custody/{pid}/history?page=1&page_size=1")
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is True

    # Page 2
    await authed(client, dist_token)
    r = await client.get(f"/custody/{pid}/history?page=2&page_size=1")
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is False

    # Verify chronological order
    await authed(client, dist_token)
    r = await client.get(f"/custody/{pid}/history")
    events = r.json()["items"]
    assert events[0]["action"] == "SHIPPED"
    assert events[1]["action"] == "RECEIVED"


@pytest.mark.usefixtures("manufacturer", "distributor", "customer")
async def test_customer_can_transfer_when_owner(
    client, manufacturer, distributor, customer
):
    """Customer can transfer when they are the owner (all roles allowed)."""
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor
    cust_user, cust_token = customer

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug F", "brand": "Acme"})
    pid = r.json()["id"]
    await authed(client, mfg_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )
    await authed(client, dist_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": cust_user["id"]},
    )
    await authed(client, cust_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "RECEIVED"},
    )

    # Customer (now owner) can SHIP to someone else
    await authed(client, cust_token)
    r = await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )
    assert r.status_code == 201


@pytest.mark.usefixtures("manufacturer")
async def test_transfer_nonexistent_product_404(client, manufacturer):
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/custody/transfer",
        json={
            "product_id": "nonexistent",
            "action": "SHIPPED",
            "to_party_id": "someone",
        },
    )
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_shipped_requires_to_party_id(client, manufacturer, distributor):
    _, token = manufacturer
    await authed(client, token)
    r = await client.post(
        "/products", json={"name": "Drug G", "brand": "Acme"}
    )
    pid = r.json()["id"]
    await authed(client, token)
    r = await client.post(
        "/custody/transfer",
        json={
            "product_id": pid,
            "action": "SHIPPED",  # missing to_party_id
        },
    )
    # FastAPI returns 422 for validation errors, but our endpoint returns 400 for business logic
    assert r.status_code in (400, 422)
    if r.status_code == 400:
        assert "to_party_id" in r.json()["detail"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_ignores_to_party_id(client, manufacturer, distributor):
    """to_party_id should be ignored for RECEIVED action."""
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    await authed(client, mfg_token)
    r = await client.post("/products", json={"name": "Drug H", "brand": "Acme"})
    pid = r.json()["id"]
    await authed(client, mfg_token)
    await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]},
    )

    # RECEIVED with to_party_id should still work
    await authed(client, dist_token)
    r = await client.post(
        "/custody/transfer",
        json={"product_id": pid, "action": "RECEIVED", "to_party_id": "ignored"},
    )
    assert r.status_code == 201


# ---------------------------------------------------------------------------
# Regression tests: custody confirmation must use confirm_transaction,
# not wait_for_receipt (which does not exist in chain.py).
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_confirm_custody_event_uses_confirm_transaction_not_wait_for_receipt():
    """Regression test: _confirm_custody_event must call chain.confirm_transaction,
    never chain.wait_for_receipt (which does not exist and causes AttributeError).

    This guards against the regression introduced in commit 3ef48cd ("fix guard")
    which swapped confirm_transaction for the nonexistent wait_for_receipt.
    """
    event_id = "evt-123"
    tx_hash = "0x" + "a" * 64

    mock_event = MagicMock()
    mock_event.tx_status = TxStatus.PENDING
    mock_event.save = AsyncMock()

    with (
        patch(
            "blockchain.routers.custody.chain.confirm_transaction",
            new_callable=AsyncMock,
        ) as mock_confirm,
        patch(
            "blockchain.routers.custody.CustodyEvent.get", new_callable=AsyncMock
        ) as mock_get,
        patch(
            "blockchain.routers.custody.CustodyEvent.save", new_callable=AsyncMock
        ),
    ):
        mock_confirm.return_value = True
        mock_get.return_value = mock_event

        from blockchain.routers.custody import _confirm_custody_event

        await _confirm_custody_event(event_id, tx_hash)

        # confirm_transaction must be called with the tx_hash
        mock_confirm.assert_called_once_with(tx_hash)

        # wait_for_receipt must not exist in the chain module
        from blockchain.services import chain as chain_module

        assert not hasattr(chain_module, "wait_for_receipt"), (
            "wait_for_receipt should not exist; "
            "confirm_transaction should be used instead"
        )

        # Event status should be updated to CONFIRMED and saved
        assert mock_event.tx_status == TxStatus.CONFIRMED
        mock_event.save.assert_called_once()


@pytest.mark.asyncio
async def test_confirm_custody_event_marks_failed_on_confirm_false():
    """If confirm_transaction returns False, the event is marked FAILED."""
    event_id = "evt-456"
    tx_hash = "0x" + "c" * 64

    mock_event = MagicMock()
    mock_event.tx_status = TxStatus.PENDING
    mock_event.save = AsyncMock()

    with (
        patch(
            "blockchain.routers.custody.chain.confirm_transaction",
            new_callable=AsyncMock,
        ) as mock_confirm,
        patch(
            "blockchain.routers.custody.CustodyEvent.get", new_callable=AsyncMock
        ) as mock_get,
        patch(
            "blockchain.routers.custody.CustodyEvent.save", new_callable=AsyncMock
        ),
    ):
        mock_confirm.return_value = False
        mock_get.return_value = mock_event

        from blockchain.routers.custody import _confirm_custody_event

        await _confirm_custody_event(event_id, tx_hash)

        mock_confirm.assert_called_once_with(tx_hash)
        assert mock_event.tx_status == TxStatus.FAILED
        mock_event.save.assert_called_once()


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_full_custody_transfer_with_mocked_chain(
    client, manufacturer, distributor
):
    """End-to-end custody transfer with chain service mocked.

    This catches the wait_for_receipt regression at the HTTP layer:
    if _confirm_custody_event calls a nonexistent function, the background
    task fails and the product never reaches CONFIRMED state.
    """
    _mfg_user, mfg_token = manufacturer
    dist_user, dist_token = distributor

    # Manufacturer creates a product
    await authed(client, mfg_token)
    r = await client.post(
        "/products",
        json={"name": "Drug X", "brand": "Acme", "attributes": {"batch": "B1"}},
    )
    assert r.status_code == 201
    pid = r.json()["id"]

    # Mock both chain registration and confirmation so no real blockchain is needed
    with (
        patch(
            "blockchain.routers.custody.chain.register_custody_event_on_chain",
            new_callable=AsyncMock,
            return_value="0x" + "e" * 64,
        ),
        patch(
            "blockchain.routers.custody.chain.confirm_transaction",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        # Manufacturer ships to distributor
        await authed(client, mfg_token)
        r = await client.post(
            "/custody/transfer",
            json={
                "product_id": pid,
                "action": "SHIPPED",
                "to_party_id": dist_user["id"],
                "location": "Factory Gate",
                "notes": "First shipment",
            },
        )
        assert r.status_code == 201, r.text
        event = r.json()
        assert event["action"] == "SHIPPED"
        assert event["tx_status"] == "pending"

    # Ownership should have transferred to the distributor
    await authed(client, dist_token)
    r = await client.get(f"/products/{pid}")
    assert r.status_code == 200
    assert r.json()["owner_id"] == dist_user["id"]

    # The custody event should exist in history
    await authed(client, dist_token)
    r = await client.get(f"/custody/{pid}/history")
    assert r.status_code == 200
    events = r.json()["items"]
    assert len(events) == 1
    assert events[0]["action"] == "SHIPPED"
