from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from seed import seed_external_feeds


@pytest.mark.asyncio
async def test_seed_external_feeds_upserts_all_configured_urls():
    feed_urls = [
        "https://feeds.bbci.co.uk/russian/rss.xml",
        "https://www.kommersant.ru/rss/daily.xml",
        "https://tass.ru/rss/v2.xml",
        "https://ria.ru/export/rss2/archive/index.xml",
        "https://knife.media/feed/",
        "https://journal.tinkoff.ru/feed/",
    ]
    upsert = AsyncMock(return_value=SimpleNamespace(title="Seeded source"))
    db = SimpleNamespace(feed=SimpleNamespace(upsert=upsert))

    await seed_external_feeds(db, feed_urls)

    assert [call.kwargs["where"]["url"] for call in upsert.await_args_list] == feed_urls
    assert all(call.kwargs["data"]["update"] == {} for call in upsert.await_args_list)
