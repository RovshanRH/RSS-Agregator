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

from app.services.news_comparison_service import (
    process_new_articles_for_matching,
)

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
    await prisma.connect()

    try:
        feeds = await prisma.feed.find_many(
            where={
                "is_active": True,
            },
            order={
                "title": "asc",
            },
        )

        logger.info(
            "Starting RSS update. Active feeds: %s",
            len(feeds),
        )

        new_article_ids = []
        total_new_articles = 0
        failed_feeds = 0

        # Сначала собираем ID новых статей из всех источников.
        async def collect_new_article_ids(article_ids):
            new_article_ids.extend(article_ids)

        for feed in feeds:
            try:
                count = await fetch_and_parse_feed(
                    feed.url,
                    prisma,
                    on_new_articles=collect_new_article_ids,
                )

                total_new_articles += count

                logger.info(
                    "RSS feed updated: %s, new articles: %s",
                    feed.title,
                    count,
                )

            except Exception:
                failed_feeds += 1

                logger.exception(
                    "RSS feed update failed: %s",
                    feed.url,
                )

        # Только после обновления всех источников
        # запускаем сопоставление новых публикаций.
        matching_summary = (
            await process_new_articles_for_matching(
                prisma,
                new_article_ids,
            )
        )

        logger.info(
            "RSS update finished: feeds=%s, failed=%s, "
            "new_articles=%s, matching=%s",
            len(feeds),
            failed_feeds,
            total_new_articles,
            matching_summary,
        )

    except PrismaError:
        logger.exception(
            "Database operation failed during RSS update"
        )
        raise

    finally:
        try:
            await prisma.disconnect()
        except PrismaError:
            logger.exception(
                "Database disconnection failed after RSS update"
            )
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
