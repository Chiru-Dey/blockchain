from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from blockchain.models import (
    CustodyEvent,
    Product,
    TxStatus,
    User,
    UserRole,
)
from blockchain.schemas.custody import (
    CustodyEventOut,
    CustodyTransferRequest,
    PaginatedResponse,
)
from blockchain.security import CurrentUser, require_roles
from blockchain.services import chain
from blockchain.services.hashing import canonical_hash

router = APIRouter(prefix="/custody", tags=["custody"])

# Allow ALL roles to transfer (manufacturer ships, distributor transfers, retailer sells)
AnyRole = Annotated[User, Depends(require_roles(
    UserRole.MANUFACTURER, 
    UserRole.WHOLESALER,
    UserRole.DISTRIBUTOR, 
    UserRole.RETAILER, 
    UserRole.CUSTOMER
))]

def _to_out(e: CustodyEvent) -> CustodyEventOut:
    return CustodyEventOut(
        id=e.id,
        product_id=e.product_id,
        action=e.action,
        actor_id=e.actor_id,
        actor_role=e.actor_role,
        location=e.location,
        notes=e.notes,
        event_hash=e.event_hash,
        tx_hash=e.tx_hash,
        tx_status=e.tx_status,
        created_at=e.created_at,
    )


async def _confirm_custody_event(event_id: str, tx_hash: str) -> None:
    """Background task: wait for tx to be mined, then update status."""
    success = await chain.confirm_transaction(tx_hash)
    new_status = TxStatus.CONFIRMED if success else TxStatus.FAILED
    await CustodyEvent.find_one(CustodyEvent.id == event_id).update(
        {"$set": {"tx_status": new_status.value}}
    )


@router.post("/transfer", response_model=CustodyEventOut, status_code=status.HTTP_201_CREATED)
async def transfer_product(
    body: CustodyTransferRequest,
    user: AnyRole,
    background_tasks: BackgroundTasks,
) -> CustodyEventOut:
    product = await Product.get(body.product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    
    # 1. Logic for RECEIVED (Acknowledgement)
    if body.action.value == "RECEIVED":
        # Security: Only the current owner can mark as received
        if product.owner_id != user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the current owner can mark as received.")
        # Note: We do NOT change product.owner_id here. Ownership is already with the user.
        
    # 2. Logic for SHIPPED / SOLD (Transfer)
    else:
        if not body.to_party_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "to_party_id is required for shipping/selling.")
        # Transfer ownership to the new party
        product.owner_id = body.to_party_id
        await product.save()

    # 3. Build the event payload (Same for both)
    event_id = uuid4().hex
    event_payload = {
        "event_id": event_id,
        "product_id": product.id,
        "action": body.action.value,
        "actor_id": user.id,
        "actor_role": user.role.value,
        "location": body.location,
        "notes": body.notes,
    }
    event_hash = canonical_hash(event_payload)

    # 4. Create the custody event
    event = CustodyEvent(
        id=event_id,
        product_id=product.id,
        action=body.action,
        actor_id=user.id,
        actor_role=user.role.value,
        location=body.location,
        notes=body.notes,
        event_hash=event_hash,
        tx_status=TxStatus.PENDING,
    )
    await event.insert()

    # 5. Send to chain
    try:
        tx_hash = await chain.register_custody_event_on_chain(
            product.product_id_hash, event_hash
        )
        event.tx_hash = tx_hash
        await event.save()
        background_tasks.add_task(_confirm_custody_event, event.id, tx_hash)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Custody chain tx failed: {e}")
        event.tx_status = TxStatus.FAILED
        await event.save()
        
    return _to_out(event)


@router.get("/{product_id}/history", response_model=PaginatedResponse[CustodyEventOut])
async def get_product_history(
    product_id: str,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> PaginatedResponse[CustodyEventOut]:
    """Get the custody history for a product with pagination."""
    product = await Product.get(product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")

    skip = (page - 1) * page_size
    # Fetch page_size + 1 to detect if there are more pages
    events = await CustodyEvent.find(
        CustodyEvent.product_id == product_id
    ).sort(CustodyEvent.created_at).skip(skip).limit(page_size + 1).to_list()

    has_more = len(events) > page_size
    items = [_to_out(e) for e in events[:page_size]]
    return PaginatedResponse[
        CustodyEventOut
    ](items=items, page=page, page_size=page_size, has_more=has_more)