from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from prisma.enums import Role

from app.api import auth as auth_api
from app.api import deps as deps_api
from app.api import feeds as feeds_api
from app.api import users as users_api
from app.main import app
from app.core.security import create_access_token, verify_token


@pytest_asyncio.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as api_client:
        yield api_client


@pytest.mark.asyncio
async def test_health_endpoint_returns_status_and_request_id(client):
    response = await client.get(
        "/api/health",
        headers={"X-Request-ID": "api-health-test-123"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "api-health-test-123"


@pytest.mark.asyncio
async def test_login_returns_access_and_refresh_tokens(monkeypatch, client):
    user = SimpleNamespace(id="user-1", hashed_password="stored-hash")
    find_user = AsyncMock(return_value=user)
    create_refresh_token = AsyncMock()
    monkeypatch.setattr(
        auth_api,
        "db",
        SimpleNamespace(
            user=SimpleNamespace(find_unique=find_user),
            refreshtoken=SimpleNamespace(create=create_refresh_token),
        ),
    )
    monkeypatch.setattr(auth_api, "verify_password", lambda password, hashed: True)

    response = await client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "password123"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert verify_token(payload["access_token"])["type"] == "access"
    assert verify_token(payload["refresh_token"])["type"] == "refresh"
    find_user.assert_awaited_once_with(where={"email": "user@example.com"})
    create_refresh_token.assert_awaited_once()


@pytest.mark.asyncio
async def test_profile_requires_a_valid_access_token(monkeypatch, client):
    user = SimpleNamespace(
        id="user-1",
        name="Test User",
        email="user@example.com",
        role=Role.user,
        createdAt=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    find_user = AsyncMock(return_value=user)
    monkeypatch.setattr(
        users_api,
        "db",
        SimpleNamespace(user=SimpleNamespace(find_unique=find_user)),
    )
    monkeypatch.setattr(
        deps_api,
        "db",
        SimpleNamespace(user=SimpleNamespace(find_unique=find_user)),
    )

    unauthorized = await client.get("/api/users/me")
    authorized = await client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {create_access_token({'sub': user.id})}"},
    )

    assert unauthorized.status_code == 401
    assert authorized.status_code == 200
    assert authorized.json() == {
        "id": "user-1",
        "name": "Test User",
        "email": "user@example.com",
        "role": "user",
        "createdAt": "2025-01-01T00:00:00+00:00",
    }


@pytest.mark.asyncio
async def test_source_list_returns_paginated_results(monkeypatch, client):
    source = {"id": "source-1", "title": "Example"}
    find_sources = AsyncMock(return_value=[source])
    count_sources = AsyncMock(return_value=1)
    monkeypatch.setattr(
        feeds_api,
        "db",
        SimpleNamespace(
            feed=SimpleNamespace(find_many=find_sources, count=count_sources)
        ),
    )

    response = await client.get("/api/sources?page=2&limit=5&q=example")

    assert response.status_code == 200
    assert response.json() == {
        "data": [source],
        "page": 2,
        "limit": 5,
        "total": 1,
    }
    assert find_sources.await_args.kwargs["skip"] == 5
    assert find_sources.await_args.kwargs["take"] == 5


@pytest.mark.asyncio
async def test_admin_source_creation_rejects_anonymous_user(client):
    response = await client.post(
        "/api/sources",
        json={"url": "https://example.test/rss.xml"},
    )

    assert response.status_code == 401
