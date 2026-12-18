
import asyncio
import logging
import ssl
from asyncio import to_thread
from datetime import datetime, timezone

import feedparser
import httpx
import truststore
from prisma import Prisma

from app.core.config import settings
from app.core.cache import invalidate_cache
from app.services.theme_classifier import classify_article

from collections.abc import Awaitable, Callable


logger = logging.getLogger(__name__)


HEADERS = {
    "User-Agent": settings.USER_AGENT,
    "Accept": (
        "application/rss+xml, application/xml, "
        "application/atom+xml, text/xml, */*"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
}

RSS_INSERT_BATCH_SIZE = 500

# Тайм-ауты подключения и получения ответа.
RSS_TIMEOUT = httpx.Timeout(
    30.0,
    connect=15.0,
)

# Максимальное количество попыток загрузки RSS.
RSS_MAX_RETRIES = 3

# Используем системное хранилище SSL-сертификатов.
SSL_CONTEXT = truststore.SSLContext(
    ssl.PROTOCOL_TLS_CLIENT
)

NewArticlesCallback = Callable[
    [list[str]],
    Awaitable[None],
]


async def _record_feed_failure(
    prisma: Prisma,
    feed_id: str | None,
    error: Exception,
) -> None:
    """
    Увеличивает количество последовательных ошибок загрузки RSS.
    """

    if not feed_id:
        return

    try:
        feed = await prisma.feed.find_unique(
            where={"id": feed_id}
        )

        if feed is None:
            return

        await prisma.feed.update(
            where={"id": feed_id},
            data={
                "consecutive_failures": (
                    feed.consecutive_failures + 1
                ),
                "last_fetch_error": (
                    f"{type(error).__name__}: {error}"
                )[:2000],
            },
        )

        await invalidate_cache(
            "sources:list",
            "sources:detail",
        )

    except Exception:
        logger.exception(
            "Failed to record RSS error for feed_id=%s",
            feed_id,
        )


async def fetch_and_parse_feed(
    url: str,
    prisma: Prisma,
    on_new_articles: NewArticlesCallback | None = None,
) -> int:
    """
    Загружает RSS, сохраняет новые публикации,
    классифицирует их и передаёт ID новых статей
    вызывающему процессу для дальнейшего сопоставления.

    Возвращает количество созданных статей.
    """

    # --------------------------------------------------
    # 1. Проверяем состояние источника
    # --------------------------------------------------

    db_feed = await prisma.feed.find_unique(
        where={"url": url}
    )

    if db_feed and not db_feed.is_active:
        logger.info(
            "Skipping archived RSS feed: %s",
            url,
        )
        return 0

    # --------------------------------------------------
    # 2. Загружаем RSS
    # --------------------------------------------------

    response = None

    try:
        async with httpx.AsyncClient(
            timeout=RSS_TIMEOUT,
            headers=HEADERS,
            follow_redirects=True,
            verify=SSL_CONTEXT,
        ) as client:

            for attempt in range(RSS_MAX_RETRIES):
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                    break

                except httpx.TimeoutException:
                    if attempt == RSS_MAX_RETRIES - 1:
                        raise

                    delay = 2 ** attempt

                    logger.warning(
                        "RSS timeout for %s. Retry %s/%s in %s sec",
                        url,
                        attempt + 1,
                        RSS_MAX_RETRIES,
                        delay,
                    )

                    await asyncio.sleep(delay)

    except httpx.HTTPError as exc:
        await _record_feed_failure(
            prisma,
            db_feed.id if db_feed else None,
            exc,
        )

        logger.exception(
            "Failed to fetch RSS feed: %s",
            url,
        )
        raise

    if response is None:
        raise RuntimeError(
            f"RSS response was not received: {url}"
        )

    # --------------------------------------------------
    # 3. Разбираем RSS
    # --------------------------------------------------

    try:
        feed_data = await to_thread(
            feedparser.parse,
            response.content,
        )

    except Exception as exc:
        await _record_feed_failure(
            prisma,
            db_feed.id if db_feed else None,
            exc,
        )

        logger.exception(
            "Failed to parse RSS feed: %s",
            url,
        )
        raise

    if feed_data.bozo:
        logger.warning(
            "RSS feed contains malformed content: %s (%s)",
            url,
            feed_data.bozo_exception,
        )

    # --------------------------------------------------
    # 4. Находим или создаём источник
    # --------------------------------------------------

    if db_feed is None:
        db_feed = await prisma.feed.create(
            data={
                "url": url,
                "title": feed_data.feed.get("title", url),
                "description": feed_data.feed.get("subtitle"),
            }
        )

    # Получаем темы один раз.
    themes = await prisma.theme.find_many()

    # --------------------------------------------------
    # 5. Подготавливаем статьи
    # --------------------------------------------------

    articles_data = []

    for entry in feed_data.entries:
        link = entry.get("link")

        if not link:
            continue

        if entry.get("published_parsed"):
            published = datetime(
                *entry.published_parsed[:6],
                tzinfo=timezone.utc,
            )
        else:
            published = datetime.now(timezone.utc)

        articles_data.append({
            "feed_id": db_feed.id,
            "title": entry.get("title", "No Title"),
            "link": link,
            "summary": entry.get("summary"),
            "published_at": published,
        })

    new_count = 0
    theme_links_added = 0

    # Храним ID только действительно новых статей.
    new_article_ids = set()

    # --------------------------------------------------
    # 6. Пакетное сохранение и классификация
    # --------------------------------------------------

    for start in range(
        0,
        len(articles_data),
        RSS_INSERT_BATCH_SIZE,
    ):
        batch = articles_data[
            start:start + RSS_INSERT_BATCH_SIZE
        ]

        if not batch:
            continue

        batch_links = list({
            item["link"]
            for item in batch
        })

        # Запоминаем, какие ссылки уже существовали в БД.
        existing_articles = await prisma.article.find_many(
            where={
                "link": {
                    "in": batch_links,
                }
            }
        )

        existing_links = {
            article.link
            for article in existing_articles
        }

        # Сохраняем новые статьи.
        created = await prisma.article.create_many(
            data=batch,
            skip_duplicates=True,
        )

        new_count += created

        # Получаем статьи после сохранения.
        saved_articles = await prisma.article.find_many(
            where={
                "link": {
                    "in": batch_links,
                }
            },
            include={
                "themes": True,
            },
        )

        for article in saved_articles:

            # Добавляем в список только новые публикации.
            if article.link not in existing_links:
                new_article_ids.add(article.id)

            if not themes:
                continue

            predicted_theme_ids = set(
                classify_article(
                    title=article.title,
                    summary=article.summary,
                    themes=themes,
                )
            )

            current_theme_ids = {
                theme.id
                for theme in (article.themes or [])
            }

            missing_theme_ids = (
                predicted_theme_ids - current_theme_ids
            )

            if not missing_theme_ids:
                continue

            await prisma.article.update(
                where={
                    "id": article.id,
                },
                data={
                    "themes": {
                        "connect": [
                            {"id": theme_id}
                            for theme_id in sorted(missing_theme_ids)
                        ]
                    }
                },
            )

            theme_links_added += len(missing_theme_ids)

    # --------------------------------------------------
    # 7. Отмечаем успешную загрузку RSS
    # --------------------------------------------------

    await prisma.feed.update(
        where={"id": db_feed.id},
        data={
            "last_fetched_at": datetime.now(timezone.utc),
            "consecutive_failures": 0,
            "last_fetch_error": None,
        },
    )

    # --------------------------------------------------
    # 8. Очищаем кеш
    # --------------------------------------------------

    namespaces = [
        "sources:list",
        "sources:detail",
    ]

    if new_count or theme_links_added:
        namespaces.extend([
            "articles:list",
            "articles:detail",
        ])

    await invalidate_cache(*namespaces)

    logger.info(
        "RSS processed: %s | new articles: %s | "
        "new theme links: %s",
        url,
        new_count,
        theme_links_added,
    )

    # --------------------------------------------------
    # 9. Передаём ID новых статей
    # --------------------------------------------------

    if on_new_articles and new_article_ids:
        try:
            await on_new_articles(
                sorted(new_article_ids)
            )

        except Exception:
            # Ошибка сопоставления не должна отменять загрузку RSS.
            logger.exception(
                "Failed to process newly created articles: %s",
                url,
            )

    return new_count
