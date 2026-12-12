import fnmatch

import pytest
from redis.exceptions import RedisError

from app.core import cache


class InMemoryRedis:
    def __init__(self):
        self.values = {}
        self.expirations = {}
        self.fail_operations = set()

    def _check(self, operation):
        if operation in self.fail_operations:
            raise RedisError(f"simulated Redis {operation} failure")

    async def get(self, key):
        self._check("get")
        return self.values.get(key)

    async def set(self, key, value, ex=None):
        self._check("set")
        self.values[key] = value
        self.expirations[key] = ex

    async def delete(self, *keys):
        self._check("delete")
        return sum(self.values.pop(key, None) is not None for key in keys)

    async def scan_iter(self, match):
        self._check("scan")
        for key in tuple(self.values):
            if fnmatch.fnmatchcase(key, match):
                yield key

    async def aclose(self):
        return None


@pytest.fixture
def fake_redis(monkeypatch):
    client = InMemoryRedis()
    monkeypatch.setattr(cache, "redis_client", client)
    return client
