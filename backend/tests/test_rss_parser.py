from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.services import rss_parser


RSS_XML = b"""\
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Example News</title>
    <description>News description</description>
    <item>
      <title>New article</title>
      <link>https://example.test/articles/new</link>
      <description>Article summary</description>
      <pubDate>Sun, 07 Dec 2025 12:00:00 GMT</pubDate>
    </item>
    <item>
      <title>Existing article</title>
      <link>https://example.test/articles/existing</link>
    </item>
    <item>
      <title>Article without link</title>
    </item>
  </channel>
</rss>
"""


def use_mock_http_response(monkeypatch, handler):
    async_client = httpx.AsyncClient

    def create_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return async_client(*args, **kwargs)

    monkeypatch.setattr(rss_parser.httpx, "AsyncClient", create_client)


@pytest.mark.asyncio
async def test_fetch_and_parse_feed_bulk_inserts_and_skips_duplicate_links(
    monkeypatch, fake_redis
):
    url = "https://example.test/rss.xml"

    def respond(request):
        return httpx.Response(200, content=RSS_XML, request=request)

    use_mock_http_response(monkeypatch, respond)

    feed_model = SimpleNamespace(
        find_unique=AsyncMock(return_value=None),
        create=AsyncMock(return_value=SimpleNamespace(id="feed-1")),
        update=AsyncMock(),
    )

    article_model = SimpleNamespace(
        create_many=AsyncMock(return_value=1),
        find_many=AsyncMock(
            side_effect=[
                [],  # До вставки совпадающих ссылок нет.
                [],  # После вставки тестовая выборка.
            ]
        ),
    )

    # Имитация модели Theme в Prisma.
    # Возвращаем пустой список, чтобы классификация
    # не выполнялась в этом тесте.
    theme_model = SimpleNamespace(
        find_many=AsyncMock(return_value=[]),
    )

    prisma = SimpleNamespace(
        feed=feed_model,
        article=article_model,
        theme=theme_model,
    )

    new_count = await rss_parser.fetch_and_parse_feed(url, prisma)
    theme_model.find_many.assert_awaited_once()

    assert new_count == 1
    feed_model.create.assert_awaited_once_with(
        data={
            "url": url,
            "title": "Example News",
            "description": "News description",
        }
    )
    article_model.create_many.assert_awaited_once()
    article_data = article_model.create_many.await_args.kwargs["data"][0]
    assert article_data["title"] == "New article"
    assert article_data["link"] == "https://example.test/articles/new"
    assert article_data["summary"] == "Article summary"
    assert article_data["published_at"].isoformat() == "2025-12-07T12:00:00+00:00"
    assert article_model.create_many.await_args.kwargs["skip_duplicates"] is True
    bulk_links = {
        row["link"] for row in article_model.create_many.await_args.kwargs["data"]
    }
    assert bulk_links == {
        "https://example.test/articles/new",
        "https://example.test/articles/existing",
    }
    feed_model.update.assert_awaited_once()
    assert feed_model.update.await_args.kwargs["where"] == {"id": "feed-1"}


@pytest.mark.asyncio
async def test_fetch_and_parse_feed_logs_and_reraises_http_error(
    monkeypatch, caplog
):
    url = "https://example.test/unavailable.xml"

    def fail(request):
        raise httpx.ConnectError("connection refused", request=request)

    use_mock_http_response(monkeypatch, fail)

    fake_prisma = SimpleNamespace(
        feed=SimpleNamespace(
            find_unique=AsyncMock(return_value=None),
        )
    )

    with caplog.at_level("ERROR", logger="app.services.rss_parser"):
        with pytest.raises(httpx.ConnectError):
            await rss_parser.fetch_and_parse_feed(
                url,
                prisma=fake_prisma,
            )

    assert any("Failed to fetch RSS feed" in record.message for record in caplog.records)
    assert any(url in record.message for record in caplog.records)
