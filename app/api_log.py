"""Middleware: persist API request/response logs to MySQL."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any
from urllib.parse import urlencode

from starlette.requests import Request
from starlette.responses import Response, StreamingResponse

from app.config import API_LOG_ENABLED, API_LOG_MAX_BODY_CHARS
from app.db import insert_api_log, summarize_json
from app.rate_limit import get_client_ip

logger = logging.getLogger(__name__)

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
    }
)


def _truncate(text: str | None) -> str | None:
    if text is None:
        return None
    if len(text) <= API_LOG_MAX_BODY_CHARS:
        return text
    return text[: API_LOG_MAX_BODY_CHARS] + f"\n... [truncated, total {len(text)} chars]"


def _redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in _SENSITIVE_KEYS:
            redacted[key] = "***"
        elif isinstance(value, dict):
            redacted[key] = _redact_mapping(value)
        else:
            redacted[key] = value
    return redacted


def _sanitize_request_body(raw: bytes, content_type: str) -> str | None:
    if not raw:
        return None

    charset = "utf-8"
    if "charset=" in content_type.lower():
        charset = content_type.split("charset=")[-1].split(";")[0].strip() or charset

    try:
        text = raw.decode(charset, errors="replace")
    except LookupError:
        text = raw.decode("utf-8", errors="replace")

    if "application/json" in content_type.lower():
        try:
            payload = json.loads(text)
            if isinstance(payload, dict):
                payload = _redact_mapping(payload)
            return _truncate(json.dumps(payload, ensure_ascii=False, indent=2))
        except json.JSONDecodeError:
            pass

    return _truncate(text)


def _sanitize_response_body(raw: bytes, content_type: str) -> str | None:
    if not raw:
        return None

    try:
        text = raw.decode("utf-8", errors="replace")
    except Exception:
        return _truncate(repr(raw[:512]))

    if "application/json" in content_type.lower() or text.lstrip().startswith(("{", "[")):
        return _truncate(summarize_json(text))

    if "text/event-stream" in content_type.lower():
        return _truncate(text)

    if content_type.startswith("text/") or "xml" in content_type:
        return _truncate(text)

    return _truncate(f"[binary {len(raw)} bytes, content-type={content_type}]")


def _format_query_params(request: Request) -> str | None:
    if not request.query_params:
        return None
    return urlencode(list(request.query_params.multi_items()))


def _should_log(path: str) -> bool:
    if path.startswith("/static/"):
        return False
    if path.startswith("/mcp"):
        return True
    return path.startswith("/api/") or path in {"/", "/robots.txt", "/sitemap.xml"}


async def _persist_log(**kwargs: Any) -> None:
    try:
        await asyncio.to_thread(insert_api_log, **kwargs)
    except Exception:
        logger.exception("写入 API 访问日志失败: %s %s", kwargs.get("method"), kwargs.get("path"))


def setup_api_log(app) -> None:
    if not API_LOG_ENABLED:
        return

    @app.middleware("http")
    async def api_access_log_middleware(request: Request, call_next):
        path = request.url.path
        if not _should_log(path):
            return await call_next(request)

        started = time.perf_counter()
        client_ip = get_client_ip(request)
        method = request.method
        user_agent = request.headers.get("user-agent")
        query_string = _format_query_params(request)
        content_type = request.headers.get("content-type", "")

        body_bytes = await request.body()
        request_body = _sanitize_request_body(body_bytes, content_type)

        async def receive():
            return {"type": "http.request", "body": body_bytes, "more_body": False}

        request = Request(request.scope, receive)

        response_status: int | None = None
        response_body: str | None = None
        error_message: str | None = None

        try:
            response = await call_next(request)
            response_status = response.status_code
            resp_content_type = response.headers.get("content-type", "")

            if isinstance(response, StreamingResponse):
                chunks: list[bytes] = []

                async def wrapped_stream():
                    nonlocal response_body
                    try:
                        async for chunk in response.body_iterator:
                            chunks.append(chunk)
                            yield chunk
                    finally:
                        raw = b"".join(chunks)
                        response_body = _sanitize_response_body(raw, resp_content_type)
                        duration_ms = int((time.perf_counter() - started) * 1000)
                        await _persist_log(
                            client_ip=client_ip,
                            method=method,
                            path=path,
                            query_string=query_string,
                            request_body=request_body,
                            response_status=response_status,
                            response_body=response_body,
                            duration_ms=duration_ms,
                            user_agent=user_agent,
                            error_message=error_message,
                        )

                return StreamingResponse(
                    wrapped_stream(),
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type,
                )

            body_parts: list[bytes] = []
            async for chunk in response.body_iterator:
                body_parts.append(chunk)
            raw = b"".join(body_parts)
            response_body = _sanitize_response_body(raw, resp_content_type)

            duration_ms = int((time.perf_counter() - started) * 1000)
            await _persist_log(
                client_ip=client_ip,
                method=method,
                path=path,
                query_string=query_string,
                request_body=request_body,
                response_status=response_status,
                response_body=response_body,
                duration_ms=duration_ms,
                user_agent=user_agent,
                error_message=error_message,
            )

            return Response(
                content=raw,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        except Exception as exc:
            error_message = str(exc)
            duration_ms = int((time.perf_counter() - started) * 1000)
            await _persist_log(
                client_ip=client_ip,
                method=method,
                path=path,
                query_string=query_string,
                request_body=request_body,
                response_status=response_status or 500,
                response_body=response_body,
                duration_ms=duration_ms,
                user_agent=user_agent,
                error_message=error_message,
            )
            raise
