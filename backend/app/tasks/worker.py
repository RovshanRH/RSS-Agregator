import logging
from datetime import datetime, timezone

from arq import cron
from arq.connections import RedisSettings
from prisma import Prisma
from prisma.errors import PrismaError
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.logging_config import configure_logging
from app.services.rss_parser import fetch_and_parse_feed

configure_logging()
logger = logging.getLogger(__name__)


async def on_worker_startup(ctx):
    try:
        await ctx["redis"].ping()
    except RedisError:
        logger.exception("Redis health check failed during worker startup")
        raise
    logger.info("Worker connected to Redis")


async def update_all_feeds(ctx):
    prisma = Prisma()
    try:
        await prisma.connect()
        feeds = await prisma.feed.find_many()
    except PrismaError:
        logger.exception("Database operation failed while loading RSS feeds")
        raise
    try:
        for feed in feeds:
            try:
                await fetch_and_parse_feed(feed.url, prisma)
            except Exception:
                logger.exception("RSS feed update failed: %s", feed.url)
    finally:
        try:
            await prisma.disconnect()
        except PrismaError:
            logger.exception("Database disconnection failed after RSS update")
            raise

async def cleanup_expired_tokens(ctx):
    """Удаляет истёкшие refresh-токены из БД."""
    prisma = Prisma()
    try:
        await prisma.connect()
        result = await prisma.refreshtoken.delete_many(
            where={
                "expires_at": {"lt": datetime.now(timezone.utc)}
            }
        )
        logger.info("Deleted %s expired refresh tokens", result)
    except PrismaError:
        logger.exception("Database operation failed while cleaning up tokens")
        raise
    finally:
        try:
            await prisma.disconnect()
        except PrismaError:
            logger.exception("Database disconnection failed after token cleanup")
            raise

class WorkerSettings:
    functions = [update_all_feeds, cleanup_expired_tokens]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    on_startup = on_worker_startup
    cron_jobs = [
        cron(update_all_feeds, minute={0, 15, 30, 45}),
        cron(cleanup_expired_tokens, hour=3)  # Каждую ночь в 3:00
    ]
