from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from blockchain.models import User, UserRole
from blockchain.schemas.auth import UserOut
from blockchain.security import require_roles

router = APIRouter(prefix="/users", tags=["users"])

# Shipping recipient dropdown is only relevant to B2B roles, not customers.
ShippingRole = Annotated[
    User,
    Depends(
        require_roles(
            UserRole.MANUFACTURER,
            UserRole.DISTRIBUTOR,
            UserRole.WHOLESALER,
            UserRole.RETAILER,
        )
    ),
]


@router.get(
    "",
    response_model=list[UserOut],
    status_code=status.HTTP_200_OK,
    summary="List users (for shipping recipient dropdown)",
)
async def list_users(
    user: ShippingRole,
    q: Annotated[
        str | None,
        Query(
            max_length=50,
            description="Optional username substring filter (case-insensitive). "
            "Omit to return all users so the frontend can filter client-side.",
        ),
    ] = None,
    limit: Annotated[
        int | None,
        Query(
            ge=1,
            le=100,
            description="Maximum number of users to return. "
            "Use with `q` for prefix-search style dropdowns.",
        ),
    ] = None,
) -> list[UserOut]:
    """List users for the shipping recipient dropdown.

    Returns all users by default so the frontend can fetch once on mount and
    filter client-side as the user types — avoiding chatty per-keystroke calls
    across Render (backend) and Vercel/local (frontend) free tiers.

    Optional `q` is available for server-side filtering if the list grows.
    Optional `limit` caps the result set (e.g., `?q=dist&limit=10`) for
    type-ahead dropdowns without returning the entire user base.

    Restricted to B2B roles (manufacturer, distributor, wholesaler, retailer);
    customers cannot enumerate the user base.
    """
    if q:
        import re

        pattern = re.escape(q.strip())
        users = (
            await User.find({"username": {"$regex": pattern, "$options": "i"}})
            .sort("username")
            .to_list()
        )
    else:
        users = await User.find().sort("username").to_list()

    if limit is not None:
        users = users[:limit]

    return [UserOut(id=u.id, username=u.username, role=u.role) for u in users]
