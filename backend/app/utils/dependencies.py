import uuid

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import DatabaseUnavailable, get_db
from app.models.user import User
from app.services.auth_service import signed_in_id


async def get_optional_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User | None:
    try:
        user_id = uuid.UUID(signed_in_id(request) or "")
    except ValueError:
        return None
    return await db.get(User, user_id)


async def get_user_if_reachable(request: Request, db: AsyncSession = Depends(get_db)) -> User | None:
    """For downloads, which only need the account to add to its history."""
    try:
        return await get_optional_current_user(request, db)
    except DatabaseUnavailable:
        return None


async def get_current_user(user: User | None = Depends(get_optional_current_user)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your sign-in has expired. Sign in again.")
    return user
