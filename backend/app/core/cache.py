import hashlib
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import TypeVar

from fastapi.encoders import jsonable_encoder
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)
_T = TypeVar("_T")

redis_client: Redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)


def make_cache_key(namespace: str, values: Mapping[str, object]) -> str:
    encoded_values = json.dumps(
        jsonable_encoder(values),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256(encoded_values).hexdigest()
    return f"cache:{namespace}:{digest}"


async def get_or_set_json(
    key: str,
    loader: Callable[[], Awaitable[_T]],
    ttl: int | None = None,
) -> _T:
    try:
        cached_value = await redis_client.get(key)
    except RedisError:
        logger.exception("Redis cache read failed")
        cached_value = None

    if cached_value is not None:
        try:
            return json.loads(cached_value)
        except json.JSONDecodeError:
            logger.warning("Discarding invalid JSON cache entry for key %s", key)
            try:
                await redis_client.delete(key)
            except RedisError:
                logger.exception("Redis cache cleanup failed")

    value = await loader()
    if value is not None:
        try:
            encoded_value = json.dumps(
                jsonable_encoder(value),
                separators=(",", ":"),
            )
            await redis_client.set(
                key,
                encoded_value,
                ex=ttl or settings.CACHE_TTL_SECONDS,
            )
        except RedisError:
            logger.exception("Redis cache write failed")
    return value


async def invalidate_cache(*namespaces: str) -> None:
    try:
        for namespace in namespaces:
            keys = []
            async for key in redis_client.scan_iter(match=f"cache:{namespace}:*"):
                keys.append(key)
                if len(keys) == 500:
                    await redis_client.delete(*keys)
                    keys.clear()
            if keys:
                await redis_client.delete(*keys)
    except RedisError:
        logger.exception("Redis cache invalidation failed")


async def close_cache() -> None:
    try:
        await redis_client.aclose()
    except RedisError:
        logger.exception("Redis cache client shutdown failed")
