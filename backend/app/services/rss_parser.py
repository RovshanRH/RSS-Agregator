import httpx
import feedparser
import logging
from asyncio import to_thread
from datetime import datetime, timezone
from prisma import Prisma
from prisma.errors import PrismaError
from app.core.config import settings
from app.core.cache import invalidate_cache
from app.services.theme_classifier import classify_article

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": settings.USER_AGENT,
    "Accept": "application/rss+xml, application/xml, application/atom+xml, text/xml, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",  # httpx сам разожмёт ответ
}
RSS_INSERT_BATCH_SIZE = 500


async def fetch_and_parse_feed(url: str, prisma: Prisma):
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=HEADERS) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("Failed to fetch RSS feed: %s", url)
        raise

    try:
        feed_data = await to_thread(feedparser.parse, response.content)
    except Exception:
        logger.exception("Failed to parse RSS feed: %s", url)
        raise

    if feed_data.bozo:
        logger.warning(
            "RSS feed contains malformed content: %s (%s)",
            url,
            feed_data.bozo_exception,
        )

    try:
        db_feed = await prisma.feed.find_unique(where={"url": url})
        themes = await prisma.theme.find_many()
        if not db_feed:
            db_feed = await prisma.feed.create(
                data={
                    "url": url,
                    "title": feed_data.feed.get("title", url),
                    "description": feed_data.feed.get("subtitle"),
                }
            )

        articles_data = []
        for entry in feed_data.entries:
            link = entry.get("link")
            if not link:
                continue
            if entry.get("published_parsed"):
                published = datetime(
                    *entry.published_parsed[:6], tzinfo=timezone.utc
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

        articles_data = []

        # 1. Собираем все публикации из RSS.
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

        # 2. Счётчики и пакетная обработка.
        # Важно: этот блок находится ВНЕ цикла for entry.
        new_count = 0
        theme_links_added = 0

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

            # Сохраняем статьи, пропуская дубликаты.
            created = await prisma.article.create_many(
                data=batch,
                skip_duplicates=True,
            )

            new_count += created

            # Если темы ещё не созданы, пропускаем классификацию.
            if not themes:
                continue

            # 3. Получаем сохранённые статьи вместе с их темами.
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

            # 4. Определяем темы каждой статьи.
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

                # 5. Добавляем недостающие связи Article <-> Theme.
                await prisma.article.update(
                    where={
                        "id": article.id,
                    },
                    data={
                        "themes": {
                            "connect": [
                                {"id": theme_id}
                                for theme_id in missing_theme_ids
                            ]
                        }
                    },
                )

                theme_links_added += len(missing_theme_ids)

        await prisma.feed.update(
            where={"id": db_feed.id},
            data={"last_fetched_at": datetime.now(timezone.utc)},
        )
        namespaces = ["sources:list", "sources:detail"]
        if new_count or theme_links_added:
            namespaces.extend(["articles:list", "articles:detail"])
        await invalidate_cache(*namespaces)
    except PrismaError:
        logger.exception("Failed to save RSS feed data to database: %s", url)
        raise

    return new_count
