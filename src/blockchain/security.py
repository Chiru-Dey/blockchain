import os
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from blockchain.config import settings
from blockchain.models import RevokedToken, User, UserRole

password_hash = PasswordHash.recommended()  # Argon2id
DUMMY_HASH = password_hash.hash("dummypassword")  # anti timing-enumeration

AUTH_COOKIE_NAME = "access_token"


def _set_auth_cookie(response: Response, token: str) -> None:
    """Set the JWT as an httpOnly, Secure cookie.

    httpOnly prevents JavaScript (and thus XSS) from reading the token.
    Secure ensures it is only sent over HTTPS.
    SameSite=None allows the cookie to be sent on cross-site requests,
    which is required when the frontend and backend run on different
    origins (e.g. localhost:3000 frontend calling a Render backend).
    During tests (TESTING=true) we use SameSite=lax / Secure=False because
    the ASGI test client runs over plain HTTP.
    """
    testing = os.getenv("TESTING", "false").lower() == "true"
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=not testing,
        samesite="lax" if testing else "none",
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )


def _clear_auth_cookie(response: Response) -> None:
    """Clear the httpOnly auth cookie on logout."""
    testing = os.getenv("TESTING", "false").lower() == "true"
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path="/",
        samesite="lax" if testing else "none",
    )


def hash_password(plain: str) -> str:
    return password_hash.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hash.verify(plain, hashed)


def create_access_token(user: User) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    jti = uuid.uuid4().hex  # unique token ID for concurrent login differentiation
    payload = {
        "sub": user.id,
        "role": user.role.value,
        "exp": expire,
        "jti": jti,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def revoke_token(token: str) -> None:
    """Mark a JWT's jti as revoked so it can no longer be used.

    Called on logout. The revoked record expires at the same time as the JWT
    so the collection stays bounded.
    """
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except InvalidTokenError:
        return  # nothing to revoke if the token is already invalid

    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti:
        return

    expires_at = datetime.fromtimestamp(exp, UTC) if exp else None
    if expires_at is None:
        return

    # Idempotent: ignore if already revoked.
    existing = await RevokedToken.find_one(RevokedToken.jti == jti)
    if existing is None:
        await RevokedToken(jti=jti, expires_at=expires_at).insert()


def get_token_from_request(request: Request) -> str:
    """Extract the JWT from the httpOnly cookie.

    Raises 401 if no cookie is present. This replaces the OAuth2PasswordBearer
    Authorization-header flow so tokens are never exposed to JavaScript.
    """
    creds_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = request.cookies.get(AUTH_COOKIE_NAME)
    if not token:
        raise creds_exc
    return token


async def get_current_user(request: Request) -> User:
    creds_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = get_token_from_request(request)
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = payload.get("sub")
        if not user_id:
            raise creds_exc
    except InvalidTokenError:
        raise creds_exc

    # Reject revoked tokens (e.g. logged out before natural expiry).
    jti = payload.get("jti")
    if jti:
        revoked = await RevokedToken.find_one(RevokedToken.jti == jti)
        if revoked is not None:
            raise creds_exc

    user = await User.get(user_id)
    if user is None:
        raise creds_exc
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole):
    async def _guard(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(r.value for r in roles)}",
            )
        return user

    return _guard
