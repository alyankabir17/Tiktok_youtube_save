import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.rate_limiter import check_sign_in_limit
from app.models.schemas import (
    MeResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.models.user import User
from app.services.auth_service import (
    create_access_token,
    get_user_by_email,
    hash_password,
    verify_password,
)
from app.utils.dependencies import get_optional_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        username=user.username,
        remix_enabled=user.email.lower() in settings.remix_owners,
    )


def _signed_in(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(user), user=_to_user_response(user))


@router.post("/register", response_model=TokenResponse, dependencies=[Depends(check_sign_in_limit)])
async def register(request: UserRegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    taken = HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    if await get_user_by_email(db, request.email):
        raise taken
    user = User(
        email=request.email,
        username=request.username or request.email.split("@")[0][:100],
        password_hash=await asyncio.to_thread(hash_password, request.password),
        provider="credentials",
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:  # registered twice at the same moment
        raise taken from exc
    return _signed_in(user)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(check_sign_in_limit)])
async def login(request: UserLoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await get_user_by_email(db, request.email)
    # Checking a password is slow on purpose, so it runs beside the other requests. It also runs without an
    # account: a faster answer would tell which emails are registered.
    password_hash = user.password_hash if user else None
    if not await asyncio.to_thread(verify_password, request.password, password_hash) or not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return _signed_in(user)


@router.get("/me", response_model=MeResponse)
async def me(user: User | None = Depends(get_optional_current_user)) -> MeResponse:
    return MeResponse(user=_to_user_response(user) if user else None)
