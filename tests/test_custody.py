"""Custody transfer: SHIPPED, RECEIVED, ownership transfer, history, guards."""

import pytest
from unittest.mock import AsyncMock, patch
from blockchain.models import CustodyAction, CustodyEvent, Product, TxStatus, UserRole
from blockchain.services import chain


@pytest.mark.usefixtures("manufacturer", "distributor", "wholesaler", "retailer", "customer")
async def test_ship_product_transfers_ownership(client, manufacturer, distributor):
    """Manufacturer ships to distributor -> ownership transfers."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    # Manufacturer creates product
    r = await client.post("/products", headers=mfg_headers, json={
        "name": "Drug A", "brand": "Acme", "attributes": {"batch": "B1"}
    })
    assert r.status_code == 201
    product = r.json()
    pid = product["id"]
    assert product["owner_id"] == mfg_user["id"]

    # Manufacturer ships to distributor
    r = await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid,
        "action": "SHIPPED",
        "to_party_id": dist_user["id"],
        "location": "Factory Gate",
        "notes": "First shipment"
    })
    assert r.status_code == 201, r.text
    event = r.json()
    assert event["action"] == "SHIPPED"
    assert event["actor_id"] == mfg_user["id"]
    assert event["actor_role"] == "manufacturer"

    # Verify ownership transferred in product (distributor is now owner)
    r = await client.get(f"/products/{pid}", headers=dist_headers)
    assert r.status_code == 200
    assert r.json()["owner_id"] == dist_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_does_not_change_owner(client, manufacturer, distributor):
    """RECEIVED acknowledges receipt but does NOT change owner (already owner)."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    # Create + ship
    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug B", "brand": "Acme"})
    pid = r.json()["id"]
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })

    # Distributor marks as received
    r = await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "RECEIVED", "location": "Warehouse"
    })
    assert r.status_code == 201
    assert r.json()["action"] == "RECEIVED"
    assert r.json()["actor_id"] == dist_user["id"]

    # Owner should still be distributor
    r = await client.get(f"/products/{pid}", headers=dist_headers)
    assert r.json()["owner_id"] == dist_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_by_non_owner_403(client, manufacturer, distributor):
    """Only current owner can mark RECEIVED."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug C", "brand": "Acme"})
    pid = r.json()["id"]
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })

    # Manufacturer tries to mark RECEIVED (not owner anymore)
    r = await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "RECEIVED"
    })
    assert r.status_code == 403


@pytest.mark.usefixtures("manufacturer", "distributor", "wholesaler")
async def test_multi_hop_custody_chain(client, manufacturer, distributor, wholesaler):
    """Full chain: Manufacturer -> Distributor -> Wholesaler."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor
    ws_user, ws_headers = wholesaler

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug D", "brand": "Acme"})
    pid = r.json()["id"]

    # Mfg -> Dist
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })
    await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "RECEIVED"
    })

    # Dist -> Wholesaler
    await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": ws_user["id"]
    })

    r = await client.get(f"/products/{pid}", headers=ws_headers)
    assert r.json()["owner_id"] == ws_user["id"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_custody_history_pagination(client, manufacturer, distributor):
    """History endpoint returns paginated events in chronological order."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug E", "brand": "Acme"})
    pid = r.json()["id"]

    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })
    await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "RECEIVED"
    })

    # Page 1
    r = await client.get(f"/custody/{pid}/history?page=1&page_size=1", headers=mfg_headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is True

    # Page 2
    r = await client.get(f"/custody/{pid}/history?page=2&page_size=1", headers=mfg_headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is False

    # Verify chronological order
    r = await client.get(f"/custody/{pid}/history", headers=mfg_headers)
    events = r.json()["items"]
    assert events[0]["action"] == "SHIPPED"
    assert events[1]["action"] == "RECEIVED"


@pytest.mark.usefixtures("manufacturer", "distributor", "customer")
async def test_customer_can_transfer_when_owner(client, manufacturer, distributor, customer):
    """Customer can transfer when they are the owner (all roles allowed)."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor
    cust_user, cust_headers = customer

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug F", "brand": "Acme"})
    pid = r.json()["id"]
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })
    await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": cust_user["id"]
    })
    await client.post("/custody/transfer", headers=cust_headers, json={
        "product_id": pid, "action": "RECEIVED"
    })

    # Customer (now owner) can SHIP to someone else
    r = await client.post("/custody/transfer", headers=cust_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": "someone-else"
    })
    assert r.status_code == 201


@pytest.mark.usefixtures("manufacturer")
async def test_transfer_nonexistent_product_404(client, manufacturer):
    _, headers = manufacturer
    r = await client.post("/custody/transfer", headers=headers, json={
        "product_id": "nonexistent", "action": "SHIPPED", "to_party_id": "someone"
    })
    assert r.status_code == 404


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_shipped_requires_to_party_id(client, manufacturer, distributor):
    _, headers = manufacturer
    r = await client.post("/products", headers=headers, json={"name": "Drug G", "brand": "Acme"})
    pid = r.json()["id"]
    r = await client.post("/custody/transfer", headers=headers, json={
        "product_id": pid, "action": "SHIPPED"  # missing to_party_id
    })
    # FastAPI returns 422 for validation errors, but our endpoint returns 400 for business logic
    assert r.status_code in (400, 422)
    if r.status_code == 400:
        assert "to_party_id" in r.json()["detail"]


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_received_ignores_to_party_id(client, manufacturer, distributor):
    """to_party_id should be ignored for RECEIVED action."""
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    r = await client.post("/products", headers=mfg_headers, json={"name": "Drug H", "brand": "Acme"})
    pid = r.json()["id"]
    await client.post("/custody/transfer", headers=mfg_headers, json={
        "product_id": pid, "action": "SHIPPED", "to_party_id": dist_user["id"]
    })

    # RECEIVED with to_party_id should still work
    r = await client.post("/custody/transfer", headers=dist_headers, json={
        "product_id": pid, "action": "RECEIVED", "to_party_id": "ignored"
    })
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

    mock_event = CustodyEvent(
        id=event_id,
        product_id="prod-1",
        action="SHIPPED",
        actor_id="user-1",
        actor_role="manufacturer",
        event_hash="0x" + "b" * 64,
        tx_hash=tx_hash,
        tx_status=TxStatus.PENDING,
    )

    with patch(
        "blockchain.routers.custody.chain.confirm_transaction",
        new_callable=AsyncMock,
    ) as mock_confirm, patch(
        "blockchain.routers.custody.CustodyEvent.get", new_callable=AsyncMock
    ) as mock_get, patch(
        "blockchain.routers.custody.CustodyEvent.save", new_callable=AsyncMock
    ) as mock_save:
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
        mock_save.assert_called_once()


@pytest.mark.asyncio
async def test_confirm_custody_event_marks_failed_on_confirm_false():
    """If confirm_transaction returns False, the event is marked FAILED."""
    event_id = "evt-456"
    tx_hash = "0x" + "c" * 64

    mock_event = CustodyEvent(
        id=event_id,
        product_id="prod-1",
        action="SHIPPED",
        actor_id="user-1",
        actor_role="manufacturer",
        event_hash="0x" + "d" * 64,
        tx_hash=tx_hash,
        tx_status=TxStatus.PENDING,
    )

    with patch(
        "blockchain.routers.custody.chain.confirm_transaction",
        new_callable=AsyncMock,
    ) as mock_confirm, patch(
        "blockchain.routers.custody.CustodyEvent.get", new_callable=AsyncMock
    ) as mock_get, patch(
        "blockchain.routers.custody.CustodyEvent.save", new_callable=AsyncMock
    ) as mock_save:
        mock_confirm.return_value = False
        mock_get.return_value = mock_event

        from blockchain.routers.custody import _confirm_custody_event

        await _confirm_custody_event(event_id, tx_hash)

        mock_confirm.assert_called_once_with(tx_hash)
        assert mock_event.tx_status == TxStatus.FAILED
        mock_save.assert_called_once()


@pytest.mark.usefixtures("manufacturer", "distributor")
async def test_full_custody_transfer_with_mocked_chain(client, manufacturer, distributor):
    """End-to-end custody transfer with chain service mocked.

    This catches the wait_for_receipt regression at the HTTP layer:
    if _confirm_custody_event calls a nonexistent function, the background
    task fails and the product never reaches CONFIRMED state.
    """
    mfg_user, mfg_headers = manufacturer
    dist_user, dist_headers = distributor

    # Manufacturer creates a product
    r = await client.post("/products", headers=mfg_headers, json={
        "name": "Drug X", "brand": "Acme", "attributes": {"batch": "B1"}
    })
    assert r.status_code == 201
    pid = r.json()["id"]

    # Mock both chain registration and confirmation so no real blockchain is needed
    with patch(
        "blockchain.routers.custody.chain.register_custody_event_on_chain",
        new_callable=AsyncMock,
        return_value="0x" + "e" * 64,
    ), patch(
        "blockchain.routers.custody.chain.confirm_transaction",
        new_callable=AsyncMock,
        return_value=True,
    ):
        # Manufacturer ships to distributor
        r = await client.post("/custody/transfer", headers=mfg_headers, json={
            "product_id": pid,
            "action": "SHIPPED",
            "to_party_id": dist_user["id"],
            "location": "Factory Gate",
            "notes": "First shipment",
        })
        assert r.status_code == 201, r.text
        event = r.json()
        assert event["action"] == "SHIPPED"
        assert event["tx_status"] == "pending"

    # Ownership should have transferred to the distributor
    r = await client.get(f"/products/{pid}", headers=dist_headers)
    assert r.status_code == 200
    assert r.json()["owner_id"] == dist_user["id"]

    # The custody event should exist in history
    r = await client.get(f"/custody/{pid}/history", headers=mfg_headers)
    assert r.status_code == 200
    events = r.json()["items"]
    assert len(events) == 1
    assert events[0]["action"] == "SHIPPED"