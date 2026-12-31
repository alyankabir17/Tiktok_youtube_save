from datetime import UTC, datetime, timedelta
from functools import lru_cache

import bcrypt
import jwt
from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User

MAX_BYTES = 72  # bcrypt reads no more than this


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:MAX_BYTES], bcrypt.gensalt()).decode()


@lru_cache
def _nobodys_hash() -> str:
    return hash_password("nobody has this password")


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        bcrypt.checkpw(password.encode()[:MAX_BYTES], _nobodys_hash().encode())  # takes as long as a real check
        return False
    try:
        return bcrypt.checkpw(password.encode()[:MAX_BYTES], hashed.encode())
    except ValueError:  # not a bcrypt hash
        return False


def create_access_token(user: User) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user.id), "exp": expires}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def signed_in_id(request: Request) -> str | None:
    """The user id in the request's login token, or None without a valid one."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer":
        return None
    try:
        return jwt.decode(token.strip(), settings.SECRET_KEY, algorithms=[settings.ALGORITHM]).get("sub")
    except jwt.InvalidTokenError:
        return None


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email))
