
import asyncio

from prisma import Prisma

from seed import FEED_TITLES, seed_external_feeds
from app.services.rss_parser import fetch_and_parse_feed

from app.services.news_comparison_service import (
    process_new_articles_for_matching,
)


async def main():
    db = Prisma()
    await db.connect()

    total_new_articles = 0
    failed_feeds = []

    new_article_ids = []

    async def collect_new_article_ids(article_ids):
        new_article_ids.extend(article_ids)

    try:
        # Убеждаемся, что источники существуют в базе.
        await seed_external_feeds(db, list(FEED_TITLES.keys()))

        print("\nНачинаем загрузку RSS...\n")

        # Загружаем источники последовательно.
        for url, title in FEED_TITLES.items():
            try:
                print(f"\nЗагружаем: {title}")

                count = await fetch_and_parse_feed(
                    url,
                    db,
                    on_new_articles=collect_new_article_ids,
                )

                total_new_articles += count

                print(
                    f" {title}: добавлено новых статей: {count}"
                )

            except Exception as exc:
                failed_feeds.append((title, str(exc)))

                print(f" Ошибка загрузки {title}: {exc}")

        matching_summary = await process_new_articles_for_matching(
            db,
            new_article_ids,
        )

        print("\n========== СОПОСТАВЛЕНИЕ ==========")
        print(matching_summary)

        print("\n========== ИТОГ ==========")
        print(f"Всего новых статей: {total_new_articles}")
        print(f"Успешно обработано источников: "
              f"{len(FEED_TITLES) - len(failed_feeds)}")
        print(f"Источников с ошибками: {len(failed_feeds)}")

        if failed_feeds:
            print("\nПроблемные источники:")
            for title, error in failed_feeds:
                print(f"- {title}: {error}")

    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
