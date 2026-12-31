import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import settings
from app.services.auth_service import signed_in_id

WINDOW_SECONDS = 3600
_hits: dict[str, deque[float]] = defaultdict(deque)
_last_sweep = 0.0


def _sweep(now: float) -> None:
    """Forget callers with no requests in the last hour."""
    global _last_sweep
    if now - _last_sweep < 300:
        return
    _last_sweep = now
    for key in [k for k, hits in _hits.items() if not hits or now - hits[-1] > WINDOW_SECONDS]:
        del _hits[key]


def _address(request: Request) -> str:
    return f"ip:{request.client.host if request.client else 'unknown'}"


async def check_rate_limit(request: Request) -> None:
    """Hourly limit per endpoint: by user when signed in, otherwise by IP address."""
    if user_id := signed_in_id(request):
        _count(request, f"user:{user_id}", settings.AUTH_RATE_LIMIT_PER_HOUR)
    else:
        _count(request, _address(request), settings.ANON_RATE_LIMIT_PER_HOUR)


async def check_sign_in_limit(request: Request) -> None:
    """Always by IP address. Otherwise every new account would bring more tries at someone's password."""
    _count(request, _address(request), settings.ANON_RATE_LIMIT_PER_HOUR)


def _count(request: Request, caller: str, limit: int) -> None:
    now = time.monotonic()
    _sweep(now)
    hits = _hits[f"{request.url.path}|{caller}"]
    while hits and now - hits[0] > WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= limit:
        minutes = max(1, int((WINDOW_SECONDS - (now - hits[0])) // 60) + 1)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many requests. Please try again in {minutes} minutes.",
        )
    hits.append(now)
