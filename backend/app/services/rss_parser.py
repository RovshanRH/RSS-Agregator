
import asyncio
import logging
import ssl
from asyncio import to_thread
from datetime import datetime, timezone

import feedparser
import httpx
import truststore
from prisma import Prisma
from prisma.errors import PrismaError

from app.core.config import settings
from app.core.cache import invalidate_cache
from app.services.theme_classifier import classify_article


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


async def fetch_and_parse_feed(url: str, prisma: Prisma) -> int:
    # --------------------------------------------------
    # 1. Загрузка RSS с повторными попытками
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
                        "RSS timeout for %s. "
                        "Retry %s/%s in %s sec",
                        url,
                        attempt + 1,
                        RSS_MAX_RETRIES,
                        delay,
                    )

                    await asyncio.sleep(delay)

    except httpx.HTTPError:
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
    # 2. Разбор RSS
    # --------------------------------------------------

    try:
        feed_data = await to_thread(
            feedparser.parse,
            response.content,
        )

    except Exception:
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
    # 3. Сохранение данных в PostgreSQL
    # --------------------------------------------------

    try:
        db_feed = await prisma.feed.find_unique(
            where={"url": url}
        )

        if not db_feed:
            db_feed = await prisma.feed.create(
                data={
                    "url": url,
                    "title": feed_data.feed.get("title", url),
                    "description": feed_data.feed.get("subtitle"),
                }
            )

        # Получаем темы один раз для всего RSS-источника.
        themes = await prisma.theme.find_many()

        # Собираем все публикации.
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

            articles_data.append(
                {
                    "feed_id": db_feed.id,
                    "title": entry.get("title", "No Title"),
                    "link": link,
                    "summary": entry.get("summary"),
                    "published_at": published,
                }
            )

        # Счётчики.
        new_count = 0
        theme_links_added = 0

        # --------------------------------------------------
        # 4. Пакетное сохранение и классификация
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

            # Сохраняем публикации.
            created = await prisma.article.create_many(
                data=batch,
                skip_duplicates=True,
            )

            new_count += created

            # Если тем нет, классификация пропускается.
            if not themes:
                continue

            # Получаем сохранённые статьи вместе с темами.
            batch_links = [
                article_data["link"]
                for article_data in batch
            ]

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

            # Классифицируем каждую статью.
            for article in saved_articles:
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

                # Добавляем только отсутствующие связи.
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
        # 5. Обновление времени загрузки источника
        # --------------------------------------------------

        await prisma.feed.update(
            where={"id": db_feed.id},
            data={
                "last_fetched_at": datetime.now(timezone.utc)
            },
        )

        # --------------------------------------------------
        # 6. Очистка кэша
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

    except PrismaError:
        logger.exception(
            "Failed to save RSS feed data to database: %s",
            url,
        )
        raise

    return new_count
