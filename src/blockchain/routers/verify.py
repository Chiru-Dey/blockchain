import asyncio
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status

from blockchain.models import CustodyEvent, Product, ScanLog
from blockchain.rate_limit import limiter
from blockchain.services import chain
from blockchain.services.fraud import evaluate_fraud

router = APIRouter(prefix="/verify", tags=["verify"])


@router.get("/{product_id}")
@limiter.limit("30/minute")
async def verify_product(
    request: Request,
    product_id: str,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
):
    """Public endpoint for consumers. Scans the QR and checks authenticity."""
    product = await Product.get(product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")

    # Use the direct client IP (not X-Forwarded-For, which is client-controlled
    # and can be spoofed to evade or trigger fraud rules).
    client_ip = request.client.host if request.client else "unknown"
    scan = ScanLog(
        product_id=product.id,
        ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        location="Consumer Device",
    )
    await scan.insert()

    # Fetch the on-chain hash from the blockchain (ONCE)
    on_chain_hash = await chain.get_on_chain_product_hash(product.product_id_hash)

    # Parallelize: fraud evaluation + custody history fetch
    skip = (page - 1) * page_size
    fraud_task = evaluate_fraud(product, on_chain_hash)
    # Fetch page_size + 1 to detect if there are more pages
    history_task = (
        CustodyEvent.find(CustodyEvent.product_id == product.id)
        .sort("created_at")
        .skip(skip)
        .limit(page_size + 1)
        .to_list()
    )

    result, history = await asyncio.gather(fraud_task, history_task)

    # P0 FIX: serialize the on-chain hash into the product payload so the
    # client can render the real anchor instead of a permanent "Loading…".
    result["product"]["on_chain_hash"] = on_chain_hash

    has_more = len(history) > page_size
    result["history"] = [
        {
            "id": event.id,
            "action": event.action.value,
            "actor_role": event.actor_role,
            "location": event.location,
            "notes": event.notes,
            "tx_status": event.tx_status.value,
            "created_at": event.created_at.isoformat(),
        }
        for event in history[:page_size]
    ]
    result["pagination"] = {
        "page": page,
        "page_size": page_size,
        "has_more": has_more,
    }

    scan.result = result["status"].lower()
    await scan.save()

    return result
