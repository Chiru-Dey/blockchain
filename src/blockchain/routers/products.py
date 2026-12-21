import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from blockchain.models import CustodyEvent, Product, TxStatus, User, UserRole
from blockchain.schemas.product import (
    IntegrityOut,
    PaginatedResponse,
    ProductCreate,
    ProductOut,
)
from blockchain.security import CurrentUser, require_roles
from blockchain.services import chain
from blockchain.services.hashing import canonical_hash, product_key, product_payload

router = APIRouter(prefix="/products", tags=["products"])

Manufacturer = Annotated[User, Depends(require_roles(UserRole.MANUFACTURER))]


def _to_out(p: Product) -> ProductOut:
    return ProductOut(
        id=p.id,
        product_id_hash=p.product_id_hash,
        name=p.name,
        brand=p.brand,
        attributes=p.attributes,
        owner_id=p.owner_id,
        data_hash=p.data_hash,
        tx_hash=p.tx_hash,
        tx_status=p.tx_status,
        created_at=p.created_at,
    )


async def _confirm_and_update(product_id: str, tx_hash: str) -> None:
    """Background task: wait for tx to be mined, then update status in Mongo.

    - confirm_transaction True  -> CONFIRMED
    - confirm_transaction False -> FAILED (permanent: receipt status=0 / not found)
    - raised exception          -> transient RPC/network error; leave PENDING
                                   so the reconciler retries on the next pass.
    """
    try:
        success = await chain.confirm_transaction(tx_hash)
    except Exception as e:  # noqa: BLE001 — transient RPC errors; leave PENDING
        logger = logging.getLogger(__name__)
        logger.error(
            f"Transient error confirming product {product_id} tx {tx_hash}: {e}"
        )
        return  # leave tx_status as PENDING for reconciler retry
    new_status = TxStatus.CONFIRMED if success else TxStatus.FAILED
    await Product.find_one(Product.id == product_id).update(
        {"$set": {"tx_status": new_status.value}}
    )


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreate,
    user: Manufacturer,
    background_tasks: BackgroundTasks,
) -> ProductOut:
    pid = uuid4().hex
    product_id_hash = product_key(pid)

    # Build a transient product to compute the canonical hash via shared logic
    transient = Product(
        id=pid,
        product_id_hash=product_id_hash,
        name=body.name,
        brand=body.brand,
        attributes=body.attributes,
        owner_id=user.id,
        data_hash="placeholder",
    )
    data_hash = canonical_hash(product_payload(transient))

    product = Product(
        id=pid,
        product_id_hash=product_id_hash,
        name=body.name,
        brand=body.brand,
        attributes=body.attributes,
        owner_id=user.id,
        data_hash=data_hash,
        tx_status=TxStatus.PENDING,
    )
    await product.insert()

    try:
        tx_hash = await chain.register_product_on_chain(product_id_hash, data_hash)
        product.tx_hash = tx_hash
        await product.save()
        background_tasks.add_task(_confirm_and_update, product.id, tx_hash)
    except Exception as e:  # noqa: BLE001 — any chain submission failure marks FAILED
        logger = logging.getLogger(__name__)
        logger.error(f"Product chain tx failed: {e}")
        product.tx_status = TxStatus.FAILED
        await product.save()
    return _to_out(product)


@router.get("", response_model=PaginatedResponse[ProductOut])
async def list_products(
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[ProductOut]:
    skip = (page - 1) * page_size
    # Fetch page_size + 1 to detect if there are more pages
    products = await (
        Product.find(Product.owner_id == user.id)
        .sort(-Product.created_at)
        .skip(skip)
        .limit(page_size + 1)
        .to_list()
    )
    has_more = len(products) > page_size
    items = [_to_out(p) for p in products[:page_size]]
    return PaginatedResponse[ProductOut](
        items=items, page=page, page_size=page_size, has_more=has_more
    )


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(product_id: str, user: CurrentUser) -> ProductOut:
    p = await Product.get(product_id)
    if p is None or p.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    last = (
        await CustodyEvent.find(CustodyEvent.product_id == p.id)
        .sort(-CustodyEvent.created_at)
        .first_or_none()
    )
    out = _to_out(p)
    out.last_action = last.action.value if last else None
    out.last_tx_status = last.tx_status.value if last else None
    return out


@router.get("/{product_id}/integrity", response_model=IntegrityOut)
async def integrity(product_id: str, user: CurrentUser) -> IntegrityOut:
    p = await Product.get(product_id)
    if p is None or p.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    recomputed = canonical_hash(product_payload(p))
    return IntegrityOut(
        product_id=p.id,
        stored_data_hash=p.data_hash,
        recomputed_hash=recomputed,
        matches=recomputed == p.data_hash,
    )


@router.post("/{product_id}/retry", response_model=ProductOut)
async def retry_product(
    product_id: str,
    user: CurrentUser,
    background_tasks: BackgroundTasks,
) -> ProductOut:
    """Retry a failed or pending on-chain product registration.

    Only the product owner may retry. If the product has no tx_hash, the
    registration is re-submitted to the chain; otherwise the existing tx is
    re-confirmed. Transient errors leave the status as PENDING for the
    reconciler to retry.
    """
    p = await Product.get(product_id)
    if p is None or p.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    if p.tx_status not in (TxStatus.FAILED, TxStatus.PENDING):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Cannot retry product in status {p.tx_status.value}",
        )

    if p.tx_hash:
        # Re-confirm an existing on-chain transaction.
        background_tasks.add_task(_confirm_and_update, product_id, p.tx_hash)
    else:
        # Re-submit registration to the chain.
        try:
            tx_hash = await chain.register_product_on_chain(
                p.product_id_hash, p.data_hash
            )
            p.tx_hash = tx_hash
            p.tx_status = TxStatus.PENDING
            await p.save()
            background_tasks.add_task(_confirm_and_update, product_id, tx_hash)
        except Exception as e:  # noqa: BLE001 — any chain submission failure marks FAILED
            logger = logging.getLogger(__name__)
            logger.error(f"Product {product_id} retry registration failed: {e}")
            p.tx_status = TxStatus.FAILED
            await p.save()

    return _to_out(p)


@router.get("/{product_id}/qr")
async def get_product_qr(product_id: str, user: CurrentUser):
    """Generate a QR code for the product. Only the owner can download it."""
    from blockchain.services.qr import build_verify_url, generate_qr_png

    p = await Product.get(product_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    if p.owner_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the owner can download the QR"
        )

    verify_url = build_verify_url(product_id)
    return generate_qr_png(verify_url)
