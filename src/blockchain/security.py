from datetime import UTC, datetime, timedelta
from typing import Annotated
import uuid

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from blockchain.config import settings
from blockchain.models import RevokedToken, User, UserRole

password_hash = PasswordHash.recommended()  # Argon2id
DUMMY_HASH = password_hash.hash("dummypassword")  # anti timing-enumeration

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def hash_password(plain: str) -> str:
    return password_hash.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hash.verify(plain, hashed)


def create_access_token(user: User) -> str:
    expire = datetime.now(UTC) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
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


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    creds_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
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