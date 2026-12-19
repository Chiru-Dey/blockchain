from fastapi import APIRouter, HTTPException, status

from blockchain.models import User
from blockchain.security import CurrentUser

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/lookup")
async def lookup(username: str, user: CurrentUser):
    """Find a user's ID by their username. Required for custody transfers."""
    u = await User.find_one(User.username == username)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such user")
    return {"id": u.id, "username": u.username, "role": u.role.value}