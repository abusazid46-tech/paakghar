"""API Rate Limiting using SlowAPI (Redis-backed in prod/staging, memory fallback in local dev)."""
from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings


def _storage_uri() -> str:
    if settings.APP_ENV in ("production", "staging") and settings.REDIS_URL:
        return settings.REDIS_URL
    return "memory://"


limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200/minute"],
    storage_uri=_storage_uri(),
)


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Rate limit exceeded. Please slow down and try again.",
            "retry_after": str(getattr(exc, "detail", "60s")),
        },
    )

