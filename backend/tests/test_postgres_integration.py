
import os
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit
from uuid import uuid4

import pytest
import pytest_asyncio

from prisma import Prisma
from prisma.errors import UniqueViolationError

from app.services.news_comparison_service import (
    CandidateEventConflictError,
    review_match_candidate,
)

import asyncio


@pytest_asyncio.fixture
async def postgres_test_db():
    """
    Создаёт подключение исключительно к rss_base_test.
    """

    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    parsed_url = urlsplit(database_url)
    database_name = unquote(parsed_url.path.lstrip("/"))

    if database_name != "rss_base_test":
        pytest.fail(
            "Integration tests can only use rss_base_test. "
            f"Current database: {database_name}"
        )

    if parsed_url.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        pytest.fail(
            "Integration tests must use local PostgreSQL"
        )

    test_db = Prisma(
        datasource={"url": database_url}
    )

    await test_db.connect()

    try:
        yield test_db
    finally:
        await test_db.disconnect()


@pytest.mark.asyncio
async def test_postgres_test_database_is_accessible(
    postgres_test_db,
):
    feeds_count = await postgres_test_db.feed.count()

    assert isinstance(feeds_count, int)
    assert feeds_count >= 0


@pytest_asyncio.fixture
async def integration_data(postgres_test_db):
    """
    Создаёт уникальные тестовые записи.

    После теста удаляет только записи, созданные этой фикстурой.
    """

    db = postgres_test_db
    suffix = uuid4().hex

    feed = None
    user = None
    articles = {}
    created_event_ids = set()

    try:
        feed = await db.feed.create(
            data={
                "url": f"https://integration-{suffix}.test/rss.xml",
                "title": "Integration Test Feed",
            }
        )

        user = await db.user.create(
            data={
                "email": f"integration-{suffix}@example.test",
                "hashed_password": "integration-test-password-hash",
                "name": "Integration Test Admin",
                "role": "admin",
            }
        )

        for slug in ("a", "b", "c", "d"):
            articles[slug] = await db.article.create(
                data={
                    "feed_id": feed.id,
                    "title": f"Интеграционная статья {slug.upper()}",
                    "link": f"https://integration-{suffix}.test/{slug}",
                    "summary": f"Описание статьи {slug.upper()}",
                    "published_at": datetime.now(timezone.utc),
                }
            )

        yield {
            "db": db,
            "feed": feed,
            "user": user,
            "articles": articles,
            "event_ids": created_event_ids,
        }

    finally:
        article_ids = [
            article.id for article in articles.values()
        ]

        # Находим все события, связанные с тестовыми статьями.
        event_ids = set(created_event_ids)

        if article_ids:
            links = await db.newseventarticle.find_many(
                where={
                    "article_id": {
                        "in": article_ids,
                    }
                }
            )

            event_ids.update(
                link.event_id for link in links
            )

        # Сначала удаляем события и их связи.
        if event_ids:
            await db.newsevent.delete_many(
                where={
                    "id": {
                        "in": list(event_ids),
                    }
                }
            )

        # Удаление Feed каскадно удаляет тестовые статьи,
        # их кандидатов и оставшиеся связи.
        if feed is not None:
            await db.feed.delete(
                where={"id": feed.id}
            )

        if user is not None:
            await db.user.delete(
                where={"id": user.id}
            )


async def create_test_event(data, title):
    event = await data["db"].newsevent.create(
        data={"title": title}
    )

    data["event_ids"].add(event.id)

    return event


async def create_test_event_article(
    db,
    event_id,
    article_id,
):
    return await db.newseventarticle.create(
        data={
            "event_id": event_id,
            "article_id": article_id,
            "match_score": 0.85,
            "match_method": "integration_test",
            "review_status": "accepted",
        }
    )


async def create_test_candidate(
    db,
    article_a_id,
    article_b_id,
):
    return await db.articlematchcandidate.create(
        data={
            "article_a_id": article_a_id,
            "article_b_id": article_b_id,
            "score": 0.85,
            "text_score": 0.90,
            "title_score": 0.90,
            "summary_score": 0.80,
            "theme_score": 1.0,
            "time_score": 0.95,
            "hours_difference": 1.0,
            "shared_themes": [],
            "match_method": "integration_test",
        }
    )


def enum_value(value):
    return getattr(value, "value", value)


@pytest.mark.asyncio
async def test_postgres_creates_event_from_two_articles(
    integration_data,
):
    """
    Две статьи должны образовать одно настоящее событие.
    """

    data = integration_data
    db = data["db"]
    articles = data["articles"]

    candidate = await create_test_candidate(
        db,
        articles["a"].id,
        articles["b"].id,
    )

    result = await review_match_candidate(
        db=db,
        candidate_id=candidate.id,
        review_status="accepted",
        reviewer_id=data["user"].id,
    )

    assert result.event_id is not None
    assert enum_value(result.review_status) == "accepted"

    links = await db.newseventarticle.find_many(
        where={"event_id": result.event_id}
    )

    assert len(links) == 2

    assert {
        link.article_id for link in links
    } == {
        articles["a"].id,
        articles["b"].id,
    }

    stored_event = await db.newsevent.find_unique(
        where={"id": result.event_id}
    )

    assert stored_event is not None


@pytest.mark.asyncio
async def test_postgres_attaches_third_article_to_existing_event(
    integration_data,
):
    """
    A и B уже принадлежат событию.
    При принятии B-C статья C должна присоединиться к нему.
    """

    data = integration_data
    db = data["db"]
    articles = data["articles"]

    existing_event = await create_test_event(
        data,
        "Исходное новостное событие",
    )

    await create_test_event_article(
        db,
        existing_event.id,
        articles["a"].id,
    )

    await create_test_event_article(
        db,
        existing_event.id,
        articles["b"].id,
    )

    candidate = await create_test_candidate(
        db,
        articles["b"].id,
        articles["c"].id,
    )

    result = await review_match_candidate(
        db=db,
        candidate_id=candidate.id,
        review_status="accepted",
        reviewer_id=data["user"].id,
    )

    assert result.event_id == existing_event.id

    links = await db.newseventarticle.find_many(
        where={"event_id": existing_event.id}
    )

    assert len(links) == 3

    assert {
        link.article_id for link in links
    } == {
        articles["a"].id,
        articles["b"].id,
        articles["c"].id,
    }

    # Новое событие не должно было появиться.
    events = await db.newsevent.find_many(
        where={
            "id": {
                "in": [existing_event.id],
            }
        }
    )

    assert len(events) == 1


@pytest.mark.asyncio
async def test_postgres_rejects_merging_different_events(
    integration_data,
):
    """
    Если статьи принадлежат разным событиям,
    объединение запрещается.
    """

    data = integration_data
    db = data["db"]
    articles = data["articles"]

    event_a = await create_test_event(
        data,
        "Событие A",
    )

    event_b = await create_test_event(
        data,
        "Событие B",
    )

    await create_test_event_article(
        db,
        event_a.id,
        articles["a"].id,
    )

    await create_test_event_article(
        db,
        event_b.id,
        articles["b"].id,
    )

    candidate = await create_test_candidate(
        db,
        articles["a"].id,
        articles["b"].id,
    )

    with pytest.raises(CandidateEventConflictError):
        await review_match_candidate(
            db=db,
            candidate_id=candidate.id,
            review_status="accepted",
            reviewer_id=data["user"].id,
        )

    # Кандидат должен остаться pending.
    stored_candidate = await db.articlematchcandidate.find_unique(
        where={"id": candidate.id}
    )

    assert enum_value(stored_candidate.review_status) == "pending"
    assert stored_candidate.event_id is None

    # Существующие связи должны остаться неизменными.
    links = await db.newseventarticle.find_many(
        where={
            "article_id": {
                "in": [
                    articles["a"].id,
                    articles["b"].id,
                ]
            }
        }
    )

    assert len(links) == 2

    assert {
        (link.article_id, link.event_id)
        for link in links
    } == {
        (articles["a"].id, event_a.id),
        (articles["b"].id, event_b.id),
    }


@pytest.mark.asyncio
async def test_postgres_unique_constraint_and_transaction_rollback(
    integration_data,
):
    """
    Проверяет реальную уникальность article_id
    и откат PostgreSQL-транзакции.
    """

    data = integration_data
    db = data["db"]
    articles = data["articles"]

    existing_event = await create_test_event(
        data,
        "Существующее событие",
    )

    another_event = await create_test_event(
        data,
        "Другое событие",
    )

    await create_test_event_article(
        db,
        existing_event.id,
        articles["a"].id,
    )

    temporary_event_id = None

    # Пытаемся создать событие внутри транзакции,
    # а затем повторно привязать статью A к другому событию.
    with pytest.raises(UniqueViolationError):

        async with db.tx() as transaction:

            temporary_event = await transaction.newsevent.create(
                data={
                    "title": "Событие, которое должно откатиться",
                }
            )

            temporary_event_id = temporary_event.id

            await transaction.newseventarticle.create(
                data={
                    "event_id": another_event.id,
                    "article_id": articles["a"].id,
                    "match_score": 0.90,
                    "match_method": "integration_test",
                    "review_status": "accepted",
                }
            )

    # Проверяем фактический откат временного события.
    assert temporary_event_id is not None

    rolled_back_event = await db.newsevent.find_unique(
        where={"id": temporary_event_id}
    )

    assert rolled_back_event is None

    # Первоначальная связь должна сохраниться.
    links = await db.newseventarticle.find_many(
        where={"article_id": articles["a"].id}
    )

    assert len(links) == 1
    assert links[0].event_id == existing_event.id


@pytest.mark.asyncio
async def test_postgres_concurrent_reviews_preserve_article_uniqueness(
    integration_data,
):
    """
    Два администратора одновременно подтверждают разные пары,
    содержащие одну общую статью.

    Общая статья не должна оказаться в двух событиях.
    """

    data = integration_data
    db = data["db"]
    articles = data["articles"]

    candidate_ab = await create_test_candidate(
        db,
        articles["a"].id,
        articles["b"].id,
    )

    candidate_ac = await create_test_candidate(
        db,
        articles["a"].id,
        articles["c"].id,
    )

    results = await asyncio.gather(
        review_match_candidate(
            db=db,
            candidate_id=candidate_ab.id,
            review_status="accepted",
            reviewer_id=data["user"].id,
        ),
        review_match_candidate(
            db=db,
            candidate_id=candidate_ac.id,
            review_status="accepted",
            reviewer_id=data["user"].id,
        ),
        return_exceptions=True,
    )

    successful_results = []
    conflicts = []

    for result in results:
        if isinstance(result, BaseException):
            assert isinstance(
                result,
                CandidateEventConflictError,
            )
            conflicts.append(result)
        else:
            successful_results.append(result)

    # Хотя бы один кандидат должен быть успешно обработан.
    assert len(successful_results) >= 1

    # Не более одной операции должно завершиться конфликтом.
    assert len(conflicts) <= 1

    successful_event_ids = {
        result.event_id
        for result in successful_results
    }

    # Все успешно обработанные кандидаты должны ссылаться
    # на одно и то же событие.
    assert len(successful_event_ids) == 1

    # Проверяем реальные связи в PostgreSQL.
    article_ids = [
        articles["a"].id,
        articles["b"].id,
        articles["c"].id,
    ]

    links = await db.newseventarticle.find_many(
        where={
            "article_id": {
                "in": article_ids,
            }
        }
    )

    # Одна статья не может появиться в двух событиях.
    stored_article_ids = [
        link.article_id
        for link in links
    ]

    assert len(stored_article_ids) == len(set(stored_article_ids))

    event_ids = {
        link.event_id
        for link in links
    }

    assert len(event_ids) == 1

    assert articles["a"].id in stored_article_ids
    assert len(links) in (2, 3)

    # Проверяем итоговые статусы кандидатов.
    candidates = await db.articlematchcandidate.find_many(
        where={
            "id": {
                "in": [
                    candidate_ab.id,
                    candidate_ac.id,
                ]
            }
        }
    )

    statuses = {
        getattr(candidate.review_status, "value", candidate.review_status)
        for candidate in candidates
    }

    assert statuses in (
        {"accepted"},
        {"accepted", "pending"},
    )
