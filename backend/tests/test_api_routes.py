import logging
from datetime import datetime, timedelta, timezone
from logging.handlers import BufferingHandler, RotatingFileHandler
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from prisma.enums import Role

from app.api import (
    articles as articles_api,
    auth as auth_api,
    deps as deps_api,
    favorites as favorites_api,
    feeds as feeds_api,
    notifications as notifications_api,
    system as system_api,
    themes as themes_api,
    users as users_api,
)
from app.core.security import create_access_token, create_refresh_token
from app.main import app
from app.services import article_service


MODEL_METHODS = {
    "user": ("create", "update", "delete", "find_unique"),
    "refreshtoken": ("create", "delete", "delete_many", "find_unique"),
    "securitytoken": ("delete", "find_unique"),
    "feed": ("find_many", "count", "find_unique", "create", "update", "delete"),
    "article": ("find_many", "count", "find_unique", "create", "update", "delete"),
    "theme": ("find_many", "find_unique", "create", "update", "delete"),
    "subscription": ("find_many", "count", "find_unique", "create", "delete"),
    "themesubscription": ("find_many", "count", "find_unique", "create", "delete"),
    "favorite": ("find_many", "count", "find_unique", "create", "delete"),
    "articleview": ("find_many", "count", "upsert"),
    "notification": (
        "find_many",
        "count",
        "find_unique",
        "update",
        "update_many",
    ),
}

DB_MODULES = (
    articles_api,
    auth_api,
    deps_api,
    favorites_api,
    feeds_api,
    notifications_api,
    system_api,
    themes_api,
    users_api,
    article_service,
)


def create_fake_db():
    return SimpleNamespace(
        **{
            model_name: SimpleNamespace(
                **{
                    method: AsyncMock(
                        return_value=[] if method == "find_many" else (
                            0 if method == "count" else None
                        )
                    )
                    for method in methods
                }
            )
            for model_name, methods in MODEL_METHODS.items()
        }
    )


def authorize_as(fake_db, role=Role.user):
    actor = SimpleNamespace(
        id="test-user",
        role=role,
        name="Test User",
        email="test@example.com",
        hashed_password="stored-hash",
        createdAt=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    fake_db.user.find_unique = AsyncMock(return_value=actor)
    token = create_access_token(data={"sub": actor.id})
    return {"Authorization": f"Bearer {token}"}, actor


@pytest_asyncio.fixture
async def api_env(monkeypatch, fake_redis):
    fake_db = create_fake_db()
    for module in DB_MODULES:
        monkeypatch.setattr(module, "db", fake_db)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, fake_db


@pytest.mark.asyncio
async def test_public_article_listing_reuses_cached_response(monkeypatch, api_env):
    client, _ = api_env
    result = {"data": [], "page": 1, "limit": 20, "total": 0}
    loader = AsyncMock(return_value=result)
    monkeypatch.setattr(articles_api, "list_articles", loader)

    first = await client.get("/api/articles")
    second = await client.get("/api/articles")

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == result
    loader.assert_awaited_once()


@pytest.mark.asyncio
async def test_register_creates_user(api_env):
    client, fake_db = api_env
    fake_db.user.create.return_value = SimpleNamespace(id="new-user")

    response = await client.post(
        "/api/auth/register",
        json={
            "email": "new@example.com",
            "password": "password123",
            "name": "New User",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "message": "User registered successfully",
        "user_id": "new-user",
    }
    assert fake_db.user.create.await_args.kwargs["data"]["email"] == "new@example.com"


@pytest.mark.asyncio
async def test_logout_revokes_user_refresh_tokens(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)

    response = await client.delete("/api/auth/logout", headers=headers)

    assert response.status_code == 204
    fake_db.refreshtoken.delete_many.assert_awaited_once_with(
        where={"user_id": actor.id}
    )


@pytest.mark.asyncio
async def test_refresh_reissues_tokens_and_replaces_stored_session(api_env):
    client, fake_db = api_env
    old_token = create_refresh_token({"sub": "test-user"})
    fake_db.refreshtoken.find_unique.return_value = SimpleNamespace(
        id="stored-refresh",
        user_id="test-user",
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )

    response = await client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_token},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["access_token"]
    assert payload["refresh_token"]
    fake_db.refreshtoken.delete.assert_awaited_once_with(
        where={"id": "stored-refresh"}
    )
    fake_db.refreshtoken.create.assert_awaited_once()


@pytest.mark.asyncio
async def test_change_password_updates_hash_and_revokes_sessions(monkeypatch, api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    monkeypatch.setattr(auth_api, "verify_password", lambda plain, stored: True)
    monkeypatch.setattr(auth_api, "get_password_hash", lambda password: "new-hash")

    response = await client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"old_password": "old-password", "new_password": "new-password"},
    )

    assert response.status_code == 200
    assert response.json() == {"message": "Password has been changed"}
    assert fake_db.user.update.await_args.kwargs == {
        "where": {"id": actor.id},
        "data": {"hashed_password": "new-hash"},
    }
    fake_db.refreshtoken.delete_many.assert_awaited_once_with(
        where={"user_id": actor.id}
    )


@pytest.mark.asyncio
async def test_reset_password_consumes_token_and_revokes_sessions(
    monkeypatch, api_env
):
    client, fake_db = api_env
    fake_db.securitytoken.find_unique.return_value = SimpleNamespace(
        id="reset-token",
        user_id="test-user",
        purpose="password_reset",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    monkeypatch.setattr(auth_api, "get_password_hash", lambda password: "new-hash")

    response = await client.post(
        "/api/auth/reset-password",
        json={"token": "reset-secret", "new_password": "new-password"},
    )

    assert response.status_code == 200
    assert response.json() == {"message": "Password has been reset"}
    fake_db.user.update.assert_awaited_once_with(
        where={"id": "test-user"},
        data={"hashed_password": "new-hash"},
    )
    fake_db.securitytoken.delete.assert_awaited_once_with(
        where={"id": "reset-token"}
    )
    fake_db.refreshtoken.delete_many.assert_awaited_once_with(
        where={"user_id": "test-user"}
    )


@pytest.mark.asyncio
async def test_verify_email_consumes_verification_token(api_env):
    client, fake_db = api_env
    fake_db.securitytoken.find_unique.return_value = SimpleNamespace(
        id="verification-token",
        user_id="test-user",
        purpose="email_verification",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    response = await client.post(
        "/api/auth/verify-email",
        json={"token": "verification-secret"},
    )

    assert response.status_code == 200
    assert response.json() == {"message": "Email verified"}
    fake_db.user.update.assert_awaited_once_with(
        where={"id": "test-user"},
        data={"is_verified": True},
    )
    fake_db.securitytoken.delete.assert_awaited_once_with(
        where={"id": "verification-token"}
    )


@pytest.mark.asyncio
async def test_update_and_delete_profile(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    updated = SimpleNamespace(
        id=actor.id,
        name="Updated Name",
        email=actor.email,
        role=Role.user,
        createdAt=actor.createdAt,
    )
    fake_db.user.update.return_value = updated

    update_response = await client.patch(
        "/api/users/me",
        headers=headers,
        json={"name": "Updated Name"},
    )
    delete_response = await client.delete("/api/users/me", headers=headers)

    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated Name"
    assert fake_db.user.update.await_args.kwargs["data"] == {"name": "Updated Name"}
    assert delete_response.status_code == 204
    fake_db.user.delete.assert_awaited_once_with(where={"id": actor.id})


@pytest.mark.asyncio
async def test_source_subscription_routes(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    source = {"id": "source-1", "title": "Example"}
    fake_db.subscription.find_many.return_value = [
        SimpleNamespace(feed=source)
    ]
    fake_db.subscription.count.return_value = 1
    fake_db.feed.find_unique.return_value = source

    list_response = await client.get(
        "/api/users/me/sources?page=2&limit=5",
        headers=headers,
    )
    subscribe_response = await client.post(
        "/api/users/me/sources",
        headers=headers,
        json={"source_id": "source-1"},
    )
    fake_db.subscription.find_unique.return_value = SimpleNamespace()
    unsubscribe_response = await client.delete(
        "/api/users/me/sources/source-1",
        headers=headers,
    )

    assert list_response.status_code == 200
    assert list_response.json() == {
        "data": [source],
        "page": 2,
        "limit": 5,
        "total": 1,
    }
    assert subscribe_response.status_code == 201
    assert subscribe_response.json()["source_id"] == "source-1"
    fake_db.subscription.create.assert_awaited_once_with(
        data={"user_id": actor.id, "feed_id": "source-1"}
    )
    assert unsubscribe_response.status_code == 204
    fake_db.subscription.delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_theme_subscription_routes(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    theme = SimpleNamespace(id="theme-1", name="Science")
    fake_db.themesubscription.find_many.return_value = [
        SimpleNamespace(theme=theme)
    ]
    fake_db.themesubscription.count.return_value = 1
    fake_db.theme.find_unique.return_value = theme

    list_response = await client.get(
        "/api/users/me/themes",
        headers=headers,
    )
    subscribe_response = await client.post(
        "/api/users/me/themes",
        headers=headers,
        json={"theme_id": "theme-1"},
    )
    fake_db.themesubscription.find_unique.return_value = SimpleNamespace()
    unsubscribe_response = await client.delete(
        "/api/users/me/themes/theme-1",
        headers=headers,
    )

    assert list_response.status_code == 200
    assert list_response.json()["data"] == [{"id": "theme-1", "name": "Science"}]
    assert subscribe_response.status_code == 201
    assert subscribe_response.json()["theme_id"] == "theme-1"
    fake_db.themesubscription.create.assert_awaited_once_with(
        data={"user_id": actor.id, "theme_id": "theme-1"}
    )
    assert unsubscribe_response.status_code == 204
    fake_db.themesubscription.delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_subscription_article_feed_uses_source_subscriptions(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    fake_db.subscription.find_many.return_value = [
        SimpleNamespace(feed_id="source-1")
    ]

    response = await client.get(
        "/api/users/me/articles?filter=sources",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {"data": [], "page": 1, "limit": 20, "total": 0}
    fake_db.subscription.find_many.assert_awaited_once_with(
        where={"user_id": actor.id}
    )


@pytest.mark.asyncio
async def test_source_detail_and_stats(api_env):
    client, fake_db = api_env
    source = {"id": "source-1", "title": "Example"}
    fake_db.feed.find_unique.return_value = source
    fake_db.article.count.return_value = 4

    slash_list_response = await client.get("/api/sources/")
    detail_response = await client.get("/api/sources/source-1")
    stats_response = await client.get("/api/sources/source-1/stats")

    assert slash_list_response.status_code == 200
    assert slash_list_response.json() == {"data": [], "page": 1, "limit": 20, "total": 0}
    assert detail_response.status_code == 200
    assert detail_response.json() == source
    assert stats_response.status_code == 200
    assert stats_response.json() == {"source_id": "source-1", "articles_count": 4}


@pytest.mark.asyncio
async def test_admin_can_create_update_and_delete_source(monkeypatch, api_env):
    client, fake_db = api_env
    headers, _ = authorize_as(fake_db, Role.admin)
    source = SimpleNamespace(id="source-1", title="Example")
    fake_db.feed.find_unique.return_value = source
    fake_db.feed.update.return_value = source
    parse_feed = AsyncMock(return_value=2)
    monkeypatch.setattr(feeds_api, "fetch_and_parse_feed", parse_feed)

    create_response = await client.post(
        "/api/sources",
        headers=headers,
        json={"url": "https://example.test/rss.xml"},
    )
    slash_create_response = await client.post(
        "/api/sources/",
        headers=headers,
        json={"url": "https://example.test/rss.xml"},
    )
    update_response = await client.patch(
        "/api/sources/source-1",
        headers=headers,
        json={"title": "Updated"},
    )
    delete_response = await client.delete(
        "/api/sources/source-1",
        headers=headers,
    )

    assert create_response.status_code == 201
    assert create_response.json()["new_articles"] == 2
    assert slash_create_response.status_code == 201
    assert parse_feed.await_count == 2
    assert update_response.status_code == 200
    assert fake_db.feed.update.await_args.kwargs["data"] == {"title": "Updated"}
    assert delete_response.status_code == 204
    fake_db.feed.delete.assert_awaited_once_with(where={"id": "source-1"})


@pytest.mark.asyncio
async def test_theme_collection_and_detail_routes(api_env):
    client, fake_db = api_env
    theme = SimpleNamespace(
        id="theme-1",
        name="Science",
        createdAt=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    fake_db.theme.find_many.return_value = [theme]
    fake_db.theme.find_unique.return_value = theme

    list_response = await client.get("/api/themes?page=2&limit=3")
    slash_list_response = await client.get("/api/themes/?page=2&limit=3")
    detail_response = await client.get("/api/themes/theme-1")

    assert list_response.status_code == 200
    assert slash_list_response.status_code == 200
    assert list_response.json()[0]["id"] == "theme-1"
    assert detail_response.status_code == 200
    assert detail_response.json()["name"] == "Science"


@pytest.mark.asyncio
async def test_admin_can_create_update_and_delete_theme(api_env):
    client, fake_db = api_env
    headers, _ = authorize_as(fake_db, Role.admin)
    theme = SimpleNamespace(
        id="theme-1",
        name="Science",
        createdAt=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    fake_db.theme.create.return_value = theme
    fake_db.theme.find_unique.return_value = theme
    fake_db.theme.update.return_value = theme

    create_response = await client.post(
        "/api/themes",
        headers=headers,
        json={"name": "Science"},
    )
    slash_create_response = await client.post(
        "/api/themes/",
        headers=headers,
        json={"name": "Science"},
    )
    update_response = await client.patch(
        "/api/themes/theme-1",
        headers=headers,
        json={"name": "Updated Science"},
    )
    delete_response = await client.delete(
        "/api/themes/theme-1",
        headers=headers,
    )

    assert create_response.status_code == 201
    assert slash_create_response.status_code == 201
    assert update_response.status_code == 200
    assert fake_db.theme.update.await_args.kwargs["data"] == {
        "name": "Updated Science"
    }
    assert delete_response.status_code == 204
    fake_db.theme.delete.assert_awaited_once_with(where={"id": "theme-1"})


@pytest.mark.asyncio
async def test_article_collection_and_my_feed(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)

    list_response = await client.get("/api/articles?page=2&limit=4")
    slash_list_response = await client.get("/api/articles/?page=2&limit=4")
    feed_response = await client.get("/api/articles/my-feed", headers=headers)

    assert list_response.status_code == 200
    assert slash_list_response.status_code == 200
    assert list_response.json() == {"data": [], "page": 2, "limit": 4, "total": 0}
    assert feed_response.status_code == 200
    assert feed_response.json() == {"data": [], "page": 1, "limit": 20, "total": 0}
    fake_db.subscription.find_many.assert_awaited_once_with(
        where={"user_id": actor.id}
    )
    fake_db.themesubscription.find_many.assert_awaited_once_with(
        where={"user_id": actor.id}
    )


@pytest.mark.asyncio
async def test_admin_can_create_update_and_delete_article(api_env):
    client, fake_db = api_env
    headers, _ = authorize_as(fake_db, Role.admin)
    feed = SimpleNamespace(id="source-1")
    article = {
        "id": "article-1",
        "feed_id": "source-1",
        "title": "Original",
        "link": "https://example.test/article",
        "summary": None,
        "published_at": "2025-01-01T00:00:00Z",
    }
    fake_db.feed.find_unique.return_value = feed
    fake_db.article.create.return_value = article
    fake_db.article.find_unique.return_value = article
    fake_db.article.update.return_value = {**article, "title": "Updated"}

    create_response = await client.post(
        "/api/articles",
        headers=headers,
        json={
            "feed_id": "source-1",
            "title": "Original",
            "link": "https://example.test/article",
            "published_at": "2025-01-01T00:00:00Z",
        },
    )
    slash_create_response = await client.post(
        "/api/articles/",
        headers=headers,
        json={
            "feed_id": "source-1",
            "title": "Original",
            "link": "https://example.test/article",
            "published_at": "2025-01-01T00:00:00Z",
        },
    )
    update_response = await client.patch(
        "/api/articles/article-1",
        headers=headers,
        json={"title": "Updated"},
    )
    delete_response = await client.delete(
        "/api/articles/article-1",
        headers=headers,
    )

    assert create_response.status_code == 201
    assert slash_create_response.status_code == 201
    assert update_response.status_code == 200
    assert update_response.json()["title"] == "Updated"
    assert fake_db.article.update.await_args.kwargs["data"] == {"title": "Updated"}
    assert delete_response.status_code == 204
    fake_db.article.delete.assert_awaited_once_with(where={"id": "article-1"})


@pytest.mark.asyncio
async def test_article_detail_is_public_and_records_authenticated_view(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    article = {
        "id": "article-1",
        "title": "Example",
        "feed": {"url": "https://news.example.test/rss?token=private"},
    }
    fake_db.article.find_unique.return_value = article

    response = await client.get(
        "/api/articles/article-1",
        headers={**headers, "X-Request-ID": "read-article-test-123"},
    )

    assert response.status_code == 200
    assert response.json() == article
    fake_db.articleview.upsert.assert_awaited_once()
    assert fake_db.articleview.upsert.await_args.kwargs["where"] == {
        "user_id_article_id": {
            "user_id": actor.id,
            "article_id": "article-1",
        }
    }


@pytest.mark.asyncio
async def test_article_read_is_logged_with_user_source_and_request_id(
    api_env,
):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    fake_db.article.find_unique.return_value = {
        "id": "article-1",
        "title": "Example",
        "feed": {"url": "https://news.example.test/rss?token=private"},
    }
    activity_logger = logging.getLogger("app.user_activity")
    capture_handler = BufferingHandler(capacity=10)
    activity_logger.addHandler(capture_handler)

    try:
        response = await client.get(
            "/api/articles/article-1",
            headers={**headers, "X-Request-ID": "read-article-test-123"},
        )
    finally:
        activity_logger.removeHandler(capture_handler)

    assert response.status_code == 200
    activity = capture_handler.buffer[0]
    assert activity.request_id == "read-article-test-123"
    assert f"user_id={actor.id}" in activity.message
    assert "article_id=article-1" in activity.message
    assert "source_host=news.example.test" in activity.message
    assert "private" not in activity.message
    action_file_handler = next(
        handler
        for handler in activity_logger.handlers
        if isinstance(handler, RotatingFileHandler)
    )
    assert Path(action_file_handler.baseFilename).name == "user_actions.log"


@pytest.mark.asyncio
async def test_anonymous_article_read_does_not_log_user_activity(api_env):
    client, fake_db = api_env
    fake_db.article.find_unique.return_value = {
        "id": "article-1",
        "title": "Example",
        "feed": {"url": "https://news.example.test/rss"},
    }
    activity_logger = logging.getLogger("app.user_activity")
    capture_handler = BufferingHandler(capacity=10)
    activity_logger.addHandler(capture_handler)

    try:
        response = await client.get("/api/articles/article-1")
    finally:
        activity_logger.removeHandler(capture_handler)

    assert response.status_code == 200
    assert capture_handler.buffer == []
    fake_db.articleview.upsert.assert_not_awaited()


@pytest.mark.asyncio
async def test_viewed_articles_route_returns_paged_history(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    viewed_at = datetime(2025, 1, 1, tzinfo=timezone.utc)
    article = {"id": "article-1", "title": "Example"}
    fake_db.articleview.find_many.return_value = [
        SimpleNamespace(viewed_at=viewed_at, article=article)
    ]
    fake_db.articleview.count.return_value = 1

    response = await client.get("/api/favorites/viewed", headers=headers)

    assert response.status_code == 200
    assert response.json()["data"] == [
        {"viewed_at": "2025-01-01T00:00:00+00:00", "article": article}
    ]
    assert response.json()["total"] == 1
    fake_db.articleview.find_many.assert_awaited_once()
    assert fake_db.articleview.find_many.await_args.kwargs["where"] == {
        "user_id": actor.id
    }


@pytest.mark.asyncio
async def test_favorites_list_and_add_remove_routes(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    fake_db.favorite.find_many.return_value = []
    fake_db.favorite.count.return_value = 0
    fake_db.article.find_unique.return_value = SimpleNamespace(id="article-1")
    fake_db.favorite.find_unique.return_value = SimpleNamespace(article_id="article-1")

    list_response = await client.get("/api/favorites", headers=headers)
    slash_list_response = await client.get("/api/favorites/", headers=headers)
    add_response = await client.post(
        "/api/favorites",
        headers=headers,
        json={"article_id": "article-1"},
    )
    remove_response = await client.delete(
        "/api/favorites/article-1",
        headers=headers,
    )

    assert list_response.status_code == 200
    assert slash_list_response.status_code == 200
    assert list_response.json() == {"data": [], "page": 1, "limit": 20, "total": 0}
    assert add_response.status_code == 201
    assert add_response.json() == {"message": "Article added to favorites"}
    slash_add_response = await client.post(
        "/api/favorites/",
        headers=headers,
        json={"article_id": "article-1"},
    )
    assert slash_add_response.status_code == 201
    assert fake_db.favorite.create.await_count == 2
    assert fake_db.favorite.create.await_args.kwargs["data"] == {
        "user_id": actor.id,
        "article_id": "article-1",
    }
    assert remove_response.status_code == 204
    fake_db.favorite.delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_legacy_add_favorite_route_remains_supported(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    fake_db.article.find_unique.return_value = SimpleNamespace(id="article-1")

    response = await client.post(
        "/api/favorites/article-1",
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json() == {"message": "Article added to favorites"}
    fake_db.favorite.create.assert_awaited_once_with(
        data={"user_id": actor.id, "article_id": "article-1"}
    )


@pytest.mark.asyncio
async def test_notification_list_and_read_routes(api_env):
    client, fake_db = api_env
    headers, actor = authorize_as(fake_db)
    notification = {
        "id": "notification-1",
        "user_id": actor.id,
        "message": "Hello",
        "is_read": True,
    }
    fake_db.notification.find_many.return_value = [notification]
    fake_db.notification.count.return_value = 1
    fake_db.notification.find_unique.return_value = SimpleNamespace(
        user_id=actor.id
    )
    fake_db.notification.update.return_value = notification
    fake_db.notification.update_many.return_value = {"count": 1}

    list_response = await client.get("/api/notifications/me", headers=headers)
    read_response = await client.patch(
        "/api/notifications/me/notification-1/read",
        headers=headers,
    )
    read_all_response = await client.patch(
        "/api/notifications/me/read-all",
        headers=headers,
    )

    assert list_response.status_code == 200
    assert list_response.json()["data"] == [notification]
    assert list_response.json()["total"] == 1
    assert read_response.status_code == 200
    assert read_response.json() == notification
    fake_db.notification.update.assert_awaited_once_with(
        where={"id": "notification-1"},
        data={"is_read": True},
    )
    assert read_all_response.status_code == 200
    assert read_all_response.json() == {"updated": {"count": 1}}
    fake_db.notification.update_many.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_rss_refresh_processes_sources(monkeypatch, api_env):
    client, fake_db = api_env
    headers, _ = authorize_as(fake_db, Role.admin)
    fake_db.feed.find_many.return_value = [
        SimpleNamespace(url="https://example.test/rss.xml")
    ]
    parse_feed = AsyncMock(return_value=3)
    monkeypatch.setattr(system_api, "fetch_and_parse_feed", parse_feed)

    response = await client.get(
        "/api/system/rss/refresh",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {"refreshed_sources": 1, "new_articles": 3}
    parse_feed.assert_awaited_once_with(
        "https://example.test/rss.xml",
        fake_db,
    )


@pytest.mark.asyncio
async def test_comparison_moderation_routes_require_admin(api_env):
    client, fake_db = api_env

    headers, _ = authorize_as(fake_db, Role.user)

    # Обычный пользователь не может просматривать кандидатов.
    list_response = await client.get(
        "/api/comparison/candidates",
        headers=headers,
    )

    # Обычный пользователь не может запускать поиск.
    scan_response = await client.post(
        "/api/comparison/candidates/scan/article-1",
        headers=headers,
    )

    # Обычный пользователь не может подтверждать совпадения.
    review_response = await client.post(
        "/api/comparison/candidates/candidate-1/review",
        headers=headers,
        json={"review_status": "accepted"},
    )

    assert list_response.status_code == 403
    assert scan_response.status_code == 403
    assert review_response.status_code == 403


@pytest.mark.asyncio
async def test_anonymous_user_cannot_access_candidate_moderation(api_env):
    client, _ = api_env

    response = await client.get(
        "/api/comparison/candidates",
    )

    assert response.status_code == 401
