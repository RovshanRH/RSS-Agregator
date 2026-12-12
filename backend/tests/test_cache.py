import pytest

from app.core.cache import get_or_set_json, invalidate_cache, make_cache_key


@pytest.mark.asyncio
async def test_json_cache_uses_cached_value_until_expiration(fake_redis):
    calls = 0

    async def load_value():
        nonlocal calls
        calls += 1
        return {"items": [1, 2]}

    key = make_cache_key("articles:list", {"page": 1})
    first = await get_or_set_json(key, load_value, ttl=25)
    second = await get_or_set_json(key, load_value, ttl=25)

    assert first == second == {"items": [1, 2]}
    assert calls == 1
    assert fake_redis.expirations[key] == 25


@pytest.mark.asyncio
async def test_redis_failure_falls_back_to_database_loader(fake_redis):
    fake_redis.fail_operations.update({"get", "set"})

    async def load_value():
        return {"items": ["from-db"]}

    assert await get_or_set_json("cache:articles:list:test", load_value) == {
        "items": ["from-db"]
    }


@pytest.mark.asyncio
async def test_invalidation_removes_only_requested_namespaces(fake_redis):
    fake_redis.values.update(
        {
            "cache:articles:list:one": "[]",
            "cache:articles:detail:two": "{}",
            "cache:sources:list:three": "[]",
        }
    )

    await invalidate_cache("articles:list", "articles:detail")

    assert fake_redis.values == {"cache:sources:list:three": "[]"}
