
import asyncio

from prisma import Prisma

from seed import FEED_TITLES, seed_external_feeds
from app.services.rss_parser import fetch_and_parse_feed


async def main():
    db = Prisma()
    await db.connect()

    total_new_articles = 0
    failed_feeds = []

    try:
        # Убеждаемся, что источники существуют в базе.
        await seed_external_feeds(db, list(FEED_TITLES.keys()))

        print("\nНачинаем загрузку RSS...\n")

        # Загружаем источники последовательно.
        for url, title in FEED_TITLES.items():
            try:
                print(f"\nЗагружаем: {title}")

                count = await fetch_and_parse_feed(url, db)

                total_new_articles += count

                print(
                    f" {title}: добавлено новых статей: {count}"
                )

            except Exception as exc:
                failed_feeds.append((title, str(exc)))

                print(f" Ошибка загрузки {title}: {exc}")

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
