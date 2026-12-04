import httpx
import feedparser
from asyncio import to_thread
from datetime import datetime, timezone
from prisma import Prisma
from app.core.config import settings
from app.services.article_classifier import classify_article

HEADERS = {
    "User-Agent": settings.USER_AGENT,
    "Accept": "application/rss+xml, application/xml, application/atom+xml, text/xml, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",  # httpx сам разожмёт ответ
}


async def fetch_and_parse_feed(url: str, prisma: Prisma):
    # 1. Скачиваем содержимое RSS
    async with httpx.AsyncClient(
        timeout=10.0,
        headers=HEADERS,
        follow_redirects=True
    ) as client:
        response = await client.get(url)
        response.raise_for_status()

    # 2. Парсим XML в отдельном потоке
    feed_data = await to_thread(feedparser.parse, response.content)

    # 3. Проверяем, что это действительно RSS или Atom
    if not feed_data.version:
        raise ValueError(
            "Указанный URL не является корректной RSS/Atom-лентой. "
            "Проверьте адрес источника."
        )

    # 4. Получаем информацию об источнике
    title = feed_data.feed.get("title") or url
    description = (
        feed_data.feed.get("subtitle")
        or feed_data.feed.get("description")
    )

    db_feed = await prisma.feed.find_unique(
        where={"url": url}
    )

    # 5. Создаём источник, если его ещё нет
    if not db_feed:
        db_feed = await prisma.feed.create(
            data={
                "url": url,
                "title": title,
                "description": description
            }
        )

    all_themes = await prisma.theme.find_many()

    # 6. Сохраняем новые статьи
    new_count = 0

    for entry in feed_data.entries:
        link = entry.get("link")

        if not link:
            continue

        exists = await prisma.article.find_unique(
            where={"link": link}
        )

        if not exists:

            if entry.get("published_parsed"):
                published = datetime(
                    *entry.published_parsed[:6],
                    tzinfo=timezone.utc
                )
            else:
                published = datetime.now(timezone.utc)

            title = entry.get("title", "No Title")
            summary = entry.get("summary")

            # Определяем темы статьи
            theme_ids = classify_article(
                title,
                summary,
                all_themes
            )

            # Сохраняем статью вместе с темами
            await prisma.article.create(
                data={
                    "feed_id": db_feed.id,
                    "title": title,
                    "link": link,
                    "summary": summary,
                    "published_at": published,
                    "themes": {
                        "connect": [
                            {"id": theme_id}
                            for theme_id in theme_ids
                        ]
                    } if theme_ids else {}
                }
            )

            new_count += 1

    # 7. Обновляем время последнего парсинга
    await prisma.feed.update(
        where={"id": db_feed.id},
        data={
            "last_fetched_at": datetime.now(timezone.utc)
        }
    )

    # 8. Возвращаем количество добавленных статей
    return new_count
