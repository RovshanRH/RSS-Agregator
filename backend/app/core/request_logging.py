import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.logging_config import request_id_context

logger = logging.getLogger("app.http")
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RequestLoggingMiddleware:
    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: Callable[..., Awaitable[dict[str, Any]]],
        send: Callable[..., Awaitable[None]],
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        supplied_request_id = headers.get(b"x-request-id", b"").decode(
            "ascii", errors="ignore"
        )
        request_id = (
            supplied_request_id
            if REQUEST_ID_PATTERN.fullmatch(supplied_request_id)
            else str(uuid.uuid4())
        )
        context_token = request_id_context.set(request_id)
        state = scope.setdefault("state", {})
        state["request_id"] = request_id

        started_at = time.perf_counter()
        status_code = 500

        async def send_with_request_id(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                response_headers = list(message.get("headers", []))
                if not any(
                    key.lower() == b"x-request-id" for key, _ in response_headers
                ):
                    response_headers.append((b"x-request-id", request_id.encode()))
                message["headers"] = response_headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = (time.perf_counter() - started_at) * 1000
            client = scope.get("client")
            client_ip = client[0] if client else "unknown"
            user_id = state.get("user_id", "anonymous")
            logger.info(
                "HTTP request user=%s client_ip=%s method=%s path=%s "
                "status=%s duration_ms=%.2f",
                user_id,
                client_ip,
                scope["method"],
                scope["path"],
                status_code,
                duration_ms,
                extra={"request_id": request_id},
            )
            request_id_context.reset(context_token)
