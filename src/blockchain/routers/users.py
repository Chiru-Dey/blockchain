from typing import Annotated

from fastapi import APIRouter, Query, status

from blockchain.models import User
from blockchain.schemas.auth import UserOut
from blockchain.security import CurrentUser

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=list[UserOut],
    status_code=status.HTTP_200_OK,
    summary="List all users (for shipping recipient dropdown)",
)
async def list_users(
    q: Annotated[
        str | None,
        Query(
            default=None,
            max_length=50,
            description="Optional username substring filter (case-insensitive). "
            "Omit to return all users so the frontend can filter client-side.",
        ),
    ],
    user: CurrentUser,
) -> list[UserOut]:
    """List users for the shipping recipient dropdown.

    Returns all users by default so the frontend can fetch once on mount and
    filter client-side as the user types — avoiding chatty per-keystroke calls
    across Render (backend) and Vercel/local (frontend) free tiers.

    Optional `q` is available for server-side filtering if the list grows.
    Requires authentication (any logged-in role).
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

    return [UserOut(id=u.id, username=u.username, role=u.role) for u in users]
