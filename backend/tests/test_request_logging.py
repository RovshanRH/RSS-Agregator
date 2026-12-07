import logging

import pytest

from app.core.request_logging import RequestLoggingMiddleware


@pytest.mark.asyncio
async def test_request_id_is_returned_and_logged(caplog):
    async def app(scope, receive, send):
        scope["state"]["user_id"] = "user-123"
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )
        await send({"type": "http.response.body", "body": b"ok"})

    messages = []

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/profile",
        "headers": [(b"x-request-id", b"test-request-123")],
        "client": ("127.0.0.1", 12345),
        "state": {},
    }

    with caplog.at_level(logging.INFO, logger="app.http"):
        await RequestLoggingMiddleware(app)(scope, None, send)

    response_headers = dict(messages[0]["headers"])
    assert response_headers[b"x-request-id"] == b"test-request-123"
    access_log = next(record for record in caplog.records if record.name == "app.http")
    assert access_log.request_id == "test-request-123"
    assert "user=user-123" in access_log.message
    assert "duration_ms=" in access_log.message


@pytest.mark.asyncio
async def test_invalid_request_id_is_replaced():
    async def app(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 204,
                "headers": [],
            }
        )
        await send({"type": "http.response.body", "body": b""})

    messages = []

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/health",
        "headers": [(b"x-request-id", b"bad\r\nid")],
        "client": None,
        "state": {},
    }

    await RequestLoggingMiddleware(app)(scope, None, send)

    generated_id = dict(messages[0]["headers"])[b"x-request-id"].decode()
    assert generated_id != "bad\r\nid"
    assert len(generated_id) == 36
