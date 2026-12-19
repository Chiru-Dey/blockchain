from fastapi import APIRouter, HTTPException, Request, status

from blockchain.models import Product, ScanLog, CustodyEvent
from blockchain.services.fraud import evaluate_fraud
from blockchain.services import chain

router = APIRouter(prefix="/verify", tags=["verify"])


@router.get("/{product_id}")
async def verify_product(product_id: str, request: Request):
    """Public endpoint for consumers. Scans the QR and checks authenticity."""
    product = await Product.get(product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")

    client_ip = request.client.host if request.client else "unknown"
    scan = ScanLog(
        product_id=product.id,
        ip=client_ip,
        user_agent=request.headers.get("user-agent"),
        location="Consumer Device",
    )
    await scan.insert()

    # Fetch the on-chain hash from the blockchain
    on_chain_hash = await chain.get_on_chain_product_hash(product.product_id_hash)

    result = await evaluate_fraud(product)
    
    # Add the on-chain hash to the response
    result["product"]["on_chain_hash"] = on_chain_hash

    # Fetch custody history
    history = await CustodyEvent.find(
        CustodyEvent.product_id == product.id
    ).sort("created_at").to_list()

    # Convert to serializable format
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
        for event in history
    ]

    scan.result = result["status"].lower()
    await scan.save()

    return result