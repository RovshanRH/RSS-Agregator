import asyncio
from prisma import Prisma


FEED_TITLES = {
    "https://www.kommersant.ru/rss/main.xml": "Коммерсантъ",
    "https://tass.ru/rss/v2.xml": "ТАСС",
    "https://kp.ru/rss/allsections.xml": "Комсомольская правда",
    "https://knife.media/feed/": "Нож",
    "http://banki.ru/xml/news.rss": "Банки.ру",
    "https://nplus1.ru/rss": "N+1",
    "https://www.interfax.ru/rss.asp": "Интерфакс",
}


async def seed_feeds(db):
    for url, title in FEED_TITLES.items():

        feed = await db.feed.upsert(
            where={"url": url},
            data={
                "create": {
                    "url": url,
                    "title": title,
                },
                "update": {},
            },
        )

        print(f" Создан/найден источник: {feed.title}")


async def main():
    db = Prisma()
    await db.connect()

    try:
        await seed_feeds(db)
        print("\n RSS-источники обработаны")
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
