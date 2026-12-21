from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from blockchain.rate_limit import limiter
from blockchain.models import User
from blockchain.schemas.auth import RegisterRequest, TokenResponse, UserOut
from blockchain.security import (
    DUMMY_HASH,
    CurrentUser,
    create_access_token,
    hash_password,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("3/minute")
async def register(
    request: Request, body: RegisterRequest
) -> UserOut:
    if await User.find_one(User.username == body.username):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")

    user = User(
        username=body.username,
        hashed_password=hash_password(body.password),
        role=body.role,
    )
    await user.insert()
    return UserOut(id=user.id, username=user.username, role=user.role)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenResponse:
    """OAuth2 password flow — send as form data, not JSON.

    Frontend: POST application/x-www-form-urlencoded with username & password.
    """
    user = await User.find_one(User.username == form.username)
    if user is None:
        verify_password(form.password, DUMMY_HASH)  # equalise response time
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user))


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut(id=user.id, username=user.username, role=user.role)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    user: CurrentUser,
) -> None:
    """Revoke the current access token so it can no longer be used.

    The token remains valid until its natural expiry, but is added to the
    revoked-token store and rejected by get_current_user from this point on.
    """
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:]
        await revoke_token(token)
