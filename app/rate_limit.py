"""Rate limiting by client IP and request headers."""

from __future__ import annotations

import hashlib
from typing import Callable

from fastapi import Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.responses import JSONResponse

from app.config import (
    RATE_LIMIT_CHAT,
    RATE_LIMIT_ENABLED,
    RATE_LIMIT_HEADER,
    RATE_LIMIT_HEADER_ENABLED,
    RATE_LIMIT_HEADER_NAME,
    RATE_LIMIT_IP,
    RATE_LIMIT_IP_BLACKLIST,
    RATE_LIMIT_IP_WHITELIST,
    RATE_LIMIT_REBUILD,
    RATE_LIMIT_STORAGE_URI,
    RAG_API_KEYS,
    TRUST_X_FORWARDED_FOR,
)


def get_client_ip(request: Request) -> str:
    """Resolve client IP; honor reverse-proxy headers when deployed externally."""
    if TRUST_X_FORWARDED_FOR:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_header_key(request: Request) -> str:
    """Rate-limit bucket keyed by configured header value."""
    value = request.headers.get(RATE_LIMIT_HEADER_NAME, "").strip()
    if not value and RATE_LIMIT_HEADER_NAME.lower() == "authorization":
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            value = auth[7:].strip()
    if value:
        digest = hashlib.sha256(value.encode()).hexdigest()[:16]
        return f"hdr:{digest}"
    return f"ip:{get_client_ip(request)}"


def _check_ip_access(request: Request) -> JSONResponse | None:
    ip = get_client_ip(request)
    if RATE_LIMIT_IP_BLACKLIST and ip in RATE_LIMIT_IP_BLACKLIST:
        return JSONResponse(status_code=403, content={"detail": "IP 已被禁止访问"})
    if RATE_LIMIT_IP_WHITELIST and ip not in RATE_LIMIT_IP_WHITELIST:
        return JSONResponse(status_code=403, content={"detail": "IP 不在白名单中"})
    return None


def _check_api_key(request: Request) -> JSONResponse | None:
    if not RAG_API_KEYS:
        return None

    key = request.headers.get(RATE_LIMIT_HEADER_NAME, "").strip()
    if not key and RATE_LIMIT_HEADER_NAME.lower() == "authorization":
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            key = auth[7:].strip()

    if key in RAG_API_KEYS:
        return None
    return JSONResponse(status_code=401, content={"detail": f"缺少或无效的 {RATE_LIMIT_HEADER_NAME}"})


def _noop_decorator(func: Callable) -> Callable:
    return func


def _limit(limit: str, key_func: Callable[[Request], str]) -> Callable:
    if not RATE_LIMIT_ENABLED or not limit:
        return _noop_decorator
    return limiter.limit(limit, key_func=key_func)


def rate_limit_ip(limit: str = RATE_LIMIT_IP) -> Callable:
    return _limit(limit, get_client_ip)


def rate_limit_header(limit: str = RATE_LIMIT_HEADER) -> Callable:
    if not RATE_LIMIT_HEADER_ENABLED:
        return _noop_decorator
    return _limit(limit, get_header_key)


limiter = Limiter(
    key_func=get_client_ip,
    enabled=RATE_LIMIT_ENABLED,
    storage_uri=RATE_LIMIT_STORAGE_URI or "memory://",
    in_memory_fallback_enabled=True,
)


def setup_rate_limit(app) -> None:
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    @app.middleware("http")
    async def access_guard(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            blocked = _check_ip_access(request)
            if blocked:
                return blocked

            if request.url.path in ("/api/chat", "/api/chat/stream", "/api/rebuild"):
                denied = _check_api_key(request)
                if denied:
                    return denied

        return await call_next(request)


CHAT_LIMITS = [rate_limit_ip(RATE_LIMIT_CHAT)]
if RATE_LIMIT_HEADER_ENABLED:
    CHAT_LIMITS.append(rate_limit_header(RATE_LIMIT_HEADER))

REBUILD_LIMITS = [rate_limit_ip(RATE_LIMIT_REBUILD)]
if RATE_LIMIT_HEADER_ENABLED:
    REBUILD_LIMITS.append(rate_limit_header("10/hour"))
