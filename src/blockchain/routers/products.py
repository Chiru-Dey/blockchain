from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from blockchain.models import Product, User, UserRole
from blockchain.schemas.product import IntegrityOut, ProductCreate, ProductOut
from blockchain.security import CurrentUser, require_roles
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


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(body: ProductCreate, user: Manufacturer) -> ProductOut:
    pid = uuid4().hex
    payload = {
        "product_id": pid,
        "name": body.name,
        "brand": body.brand,
        "attributes": body.attributes,
        "owner_id": user.id,
    }
    product = Product(
        id=pid,
        product_id_hash=product_key(pid),
        name=body.name,
        brand=body.brand,
        attributes=body.attributes,
        owner_id=user.id,
        data_hash=canonical_hash(payload),
    )
    await product.insert()
    # Phase 2: submit registerProduct on-chain; tx_status stays PENDING until mined
    return _to_out(product)


@router.get("", response_model=list[ProductOut])
async def list_products(user: CurrentUser) -> list[ProductOut]:
    products = await Product.find(Product.owner_id == user.id).to_list()
    return [_to_out(p) for p in products]


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(product_id: str, user: CurrentUser) -> ProductOut:
    p = await Product.get(product_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    return _to_out(p)


@router.get("/{product_id}/integrity", response_model=IntegrityOut)
async def integrity(product_id: str, user: CurrentUser) -> IntegrityOut:
    """Off-chain self-check: re-hash the stored record and compare.

    Proves canonical hashing survives a Mongo round-trip. Phase 4 adds the
    on-chain comparison, which is what makes this tamper-EVIDENT.
    """
    p = await Product.get(product_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    recomputed = canonical_hash(product_payload(p))
    return IntegrityOut(
        product_id=p.id,
        stored_data_hash=p.data_hash,
        recomputed_hash=recomputed,
        matches=recomputed == p.data_hash,
    )