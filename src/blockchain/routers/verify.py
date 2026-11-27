from fastapi import APIRouter, HTTPException, Request, status

from blockchain.models import Product, ScanLog
from blockchain.services.fraud import evaluate_fraud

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

    result = await evaluate_fraud(product)

    scan.result = result["status"].lower()
    await scan.save()

    return result