
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.news_comparison_service import (
    CandidateAlreadyReviewedError,
    CandidateEventConflictError,
    review_match_candidate,
)

import app.services.news_comparison_service as comparison_service


class FakeTransactionContext:
    """Имитирует асинхронный контекст Prisma-транзакции."""

    def __init__(self, transaction):
        self.transaction = transaction
        self.exception_type = None

    async def __aenter__(self):
        return self.transaction

    async def __aexit__(self, exc_type, exc, traceback):
        self.exception_type = exc_type
        return False


def make_article(article_id, theme_ids=None):
    return SimpleNamespace(
        id=article_id,
        title=f"Заголовок {article_id}",
        summary=f"Описание {article_id}",
        themes=[
            SimpleNamespace(id=theme_id)
            for theme_id in (theme_ids or [])
        ],
    )


def make_candidate(status="pending"):
    return SimpleNamespace(
        id="candidate-1",
        article_a_id="article-b",
        article_b_id="article-c",
        article_a=make_article(
            "article-b",
            ["theme-a"],
        ),
        article_b=make_article(
            "article-c",
            ["theme-b"],
        ),
        score=0.85,
        match_method="theme_time_text_v2",
        review_status=status,
    )


def make_transaction(
    candidate,
    existing_links=None,
    existing_event=None,
    existing_event_themes=None,
    updated_candidate=None,
):
    if updated_candidate is None:
        updated_candidate = SimpleNamespace(
            id=candidate.id,
            review_status="accepted",
            event_id="event-1",
        )

    transaction = SimpleNamespace(
        articlematchcandidate=SimpleNamespace(
            find_unique=AsyncMock(
                side_effect=[candidate, updated_candidate]
            ),
            update_many=AsyncMock(return_value=1),
        ),
        newseventarticle=SimpleNamespace(
            find_many=AsyncMock(
                return_value=existing_links or []
            ),
            create=AsyncMock(),
        ),
        newsevent=SimpleNamespace(
            find_unique=AsyncMock(
                return_value=existing_event
            ),
            create=AsyncMock(
                return_value=SimpleNamespace(id="event-1")
            ),
        ),
        newseventtheme=SimpleNamespace(
            find_many=AsyncMock(
                return_value=existing_event_themes or []
            ),
            create=AsyncMock(),
        ),
    )

    context = FakeTransactionContext(transaction)

    fake_db = SimpleNamespace(
        tx=MagicMock(return_value=context)
    )

    return fake_db, transaction, context


@pytest.mark.asyncio
async def test_accept_candidate_attaches_third_article_to_existing_event():
    """
    A и B уже принадлежат событию.
    Подтверждаем пару B и C.
    C должна присоединиться к тому же событию.
    """

    candidate = make_candidate()

    existing_event = SimpleNamespace(
        id="event-1",
    )

    existing_links = [
        SimpleNamespace(
            event_id="event-1",
            article_id="article-b",
        )
    ]

    existing_event_themes = [
        SimpleNamespace(
            event_id="event-1",
            theme_id="theme-a",
        )
    ]

    reviewed_candidate = SimpleNamespace(
        id="candidate-1",
        review_status="accepted",
        event_id="event-1",
    )

    fake_db, transaction, _ = make_transaction(
        candidate=candidate,
        existing_links=existing_links,
        existing_event=existing_event,
        existing_event_themes=existing_event_themes,
        updated_candidate=reviewed_candidate,
    )

    result = await review_match_candidate(
        db=fake_db,
        candidate_id="candidate-1",
        review_status="accepted",
        reviewer_id="admin-1",
    )

    # Возвращён проверенный кандидат.
    assert result is reviewed_candidate

    # Новое событие не создаётся.
    transaction.newsevent.create.assert_not_awaited()

    # Существующее событие находится по его ID.
    transaction.newsevent.find_unique.assert_awaited_once_with(
        where={"id": "event-1"}
    )

    # Уже связанная статья B повторно не добавляется.
    # Добавляется только статья C.
    transaction.newseventarticle.create.assert_awaited_once_with(
        data={
            "event_id": "event-1",
            "article_id": "article-c",
            "match_score": 0.85,
            "match_method": "theme_time_text_v2",
            "review_status": "accepted",
        }
    )

    # Существующая тема не дублируется.
    # Добавляется только новая тема статьи C.
    transaction.newseventtheme.create.assert_awaited_once_with(
        data={
            "event_id": "event-1",
            "theme_id": "theme-b",
        }
    )

    # Кандидат получает статус accepted и event_id.
    transaction.articlematchcandidate.update_many.assert_awaited_once()


@pytest.mark.asyncio
async def test_accept_candidate_rejects_articles_from_different_events():
    """
    Если статьи уже принадлежат разным событиям,
    объединение должно завершиться конфликтом.
    """

    candidate = make_candidate()

    existing_links = [
        SimpleNamespace(
            event_id="event-1",
            article_id="article-b",
        ),
        SimpleNamespace(
            event_id="event-2",
            article_id="article-c",
        ),
    ]

    fake_db, transaction, context = make_transaction(
        candidate=candidate,
        existing_links=existing_links,
    )

    with pytest.raises(CandidateEventConflictError):
        await review_match_candidate(
            db=fake_db,
            candidate_id="candidate-1",
            review_status="accepted",
            reviewer_id="admin-1",
        )

    # Проверяем, что конфликт произошёл внутри транзакции.
    assert context.exception_type is CandidateEventConflictError

    # Никакие записи не создаются и не обновляются.
    transaction.newsevent.create.assert_not_awaited()
    transaction.newseventarticle.create.assert_not_awaited()
    transaction.newseventtheme.create.assert_not_awaited()

    transaction.articlematchcandidate.update_many.assert_not_awaited()


@pytest.mark.asyncio
async def test_review_candidate_twice_returns_conflict():
    """
    Уже проверенного кандидата нельзя принять повторно.
    """

    candidate = make_candidate(status="accepted")

    fake_db, transaction, context = make_transaction(
        candidate=candidate,
    )

    with pytest.raises(CandidateAlreadyReviewedError):
        await review_match_candidate(
            db=fake_db,
            candidate_id="candidate-1",
            review_status="accepted",
            reviewer_id="admin-1",
        )

    assert context.exception_type is CandidateAlreadyReviewedError

    # Проверка статуса останавливает обработку до записи связей.
    transaction.newsevent.create.assert_not_awaited()
    transaction.newseventarticle.create.assert_not_awaited()
    transaction.articlematchcandidate.update_many.assert_not_awaited()


@pytest.mark.asyncio
async def test_accept_candidate_creates_event_when_no_event_exists():
    """
    Если обе статьи ещё не входят в события,
    создаётся одно новое событие с двумя публикациями.
    """

    candidate = make_candidate()

    fake_db, transaction, _ = make_transaction(
        candidate=candidate,
        existing_links=[],
        existing_event=None,
        existing_event_themes=[],
    )

    await review_match_candidate(
        db=fake_db,
        candidate_id="candidate-1",
        review_status="accepted",
        reviewer_id="admin-1",
    )

    # Создано ровно одно событие.
    transaction.newsevent.create.assert_awaited_once()

    # Обе статьи добавлены к новому событию.
    assert transaction.newseventarticle.create.await_count == 2

    created_article_ids = {
        call.kwargs["data"]["article_id"]
        for call in transaction.newseventarticle.create.await_args_list
    }

    assert created_article_ids == {
        "article-b",
        "article-c",
    }

    # Обе темы добавлены к событию.
    assert transaction.newseventtheme.create.await_count == 2


@pytest.mark.asyncio
async def test_unique_violation_is_converted_to_candidate_event_conflict(
    monkeypatch,
):
    """
    Ошибка уникальности при создании связи статьи
    преобразуется в CandidateEventConflictError.
    """

    class SimulatedUniqueViolation(Exception):
        pass

    monkeypatch.setattr(
        comparison_service,
        "UniqueViolationError",
        SimulatedUniqueViolation,
    )

    candidate = make_candidate()

    existing_event = SimpleNamespace(id="event-1")

    existing_links = [
        SimpleNamespace(
            event_id="event-1",
            article_id="article-b",
        )
    ]

    fake_db, transaction, context = make_transaction(
        candidate=candidate,
        existing_links=existing_links,
        existing_event=existing_event,
    )

    transaction.newseventarticle.create.side_effect = (
        SimulatedUniqueViolation("duplicate article")
    )

    with pytest.raises(CandidateEventConflictError):
        await comparison_service.review_match_candidate(
            db=fake_db,
            candidate_id="candidate-1",
            review_status="accepted",
            reviewer_id="admin-1",
        )

    # Исключение выходит из транзакционного контекста.
    assert context.exception_type is SimulatedUniqueViolation

    # Кандидат не переводится в accepted.
    transaction.articlematchcandidate.update_many.assert_not_awaited()
