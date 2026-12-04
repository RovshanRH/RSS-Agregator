from arq import cron
from prisma import Prisma
from datetime import datetime, timezone
from app.services.rss_parser import fetch_and_parse_feed

async def update_all_feeds(ctx):
    prisma = Prisma()
    await prisma.connect()
    try:
        feeds = await prisma.feed.find_many()
        for feed in feeds:
            try:
                await fetch_and_parse_feed(feed.url, prisma)
            except Exception as e:
                print(f"Error parsing {feed.url}: {e}")
    finally:
        await prisma.disconnect()

async def cleanup_expired_tokens(ctx):
    """Удаляет истёкшие refresh-токены из БД."""
    prisma = Prisma()
    await prisma.connect()
    try:
        result = await prisma.refreshtoken.delete_many(
            where={
                "expires_at": {"lt": datetime.now(timezone.utc)}
            }
        )
        print(f"Cleaned up {result} expired refresh tokens")
    finally:
        await prisma.disconnect()

class WorkerSettings:
    functions = [update_all_feeds, cleanup_expired_tokens]
    cron_jobs = [
        cron(update_all_feeds, minute={0, 15, 30, 45}),
        cron(cleanup_expired_tokens, hour=3)  # Каждую ночь в 3:00
    ]
