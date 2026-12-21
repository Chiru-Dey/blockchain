from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from blockchain.models import User
from blockchain.rate_limit import limiter
from blockchain.schemas.auth import RegisterRequest, UserOut
from blockchain.security import (
    DUMMY_HASH,
    CurrentUser,
    _clear_auth_cookie,
    _set_auth_cookie,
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
async def register(request: Request, body: RegisterRequest) -> UserOut:
    if await User.find_one(User.username == body.username):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")

    user = User(
        username=body.username,
        hashed_password=hash_password(body.password),
        role=body.role,
    )
    await user.insert()
    return UserOut(id=user.id, username=user.username, role=user.role)


@router.post("/login", response_model=UserOut)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> UserOut:
    """OAuth2 password flow — send as form data, not JSON.

    On success, the JWT is set as an httpOnly cookie (not returned in the
    response body) so it is inaccessible to JavaScript / XSS.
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
    token = create_access_token(user)
    _set_auth_cookie(response, token)
    return UserOut(id=user.id, username=user.username, role=user.role)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut(id=user.id, username=user.username, role=user.role)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    user: CurrentUser,
) -> None:
    """Revoke the current access token and clear the httpOnly cookie."""
    token = request.cookies.get("access_token")
    if token:
        await revoke_token(token)
    _clear_auth_cookie(response)
