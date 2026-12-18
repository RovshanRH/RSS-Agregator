import asyncio
from datetime import datetime, timezone
from typing import Any

from prisma.errors import UniqueViolationError

from app.services.news_event_matching_service import find_similar_articles

import logging

logger = logging.getLogger(__name__)


class CandidateNotFoundError(Exception):
    pass


class CandidateAlreadyReviewedError(Exception):
    pass


class CandidateEventConflictError(Exception):
    pass


def get_value(obj: Any, field: str, default=None):
    """Получает значение из Prisma-модели или словаря."""
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


def normalize_enum_value(value):
    """Преобразует Prisma Enum в обычную строку."""
    return getattr(value, "value", value)


async def scan_and_save_candidates(
    db,
    article_id: str,
    window_hours: int = 72,
    min_score: float = 0.40,
    min_text_score: float = 0.08,
    limit: int = 100,
) -> dict:
    """
    Ищет похожие статьи и сохраняет результаты в ArticleMatchCandidate.

    Повторное сканирование не создаёт дубликаты.
    Уже проверенные кандидаты не перезаписываются.
    """

    matches = await find_similar_articles(
        db=db,
        article_id=article_id,
        window_hours=window_hours,
        min_score=min_score,
        min_text_score=min_text_score,
        limit=limit,
    )

    created = 0
    updated = 0
    skipped = 0

    for match in matches:
        candidate_article_id = match.get("article_id")

        if not candidate_article_id or candidate_article_id == article_id:
            skipped += 1
            continue

        # Сортируем ID, чтобы A-B и B-A считались одной парой.
        article_a_id, article_b_id = sorted(
            [article_id, candidate_article_id]
        )

        unique_filter = {
            "article_a_id_article_b_id": {
                "article_a_id": article_a_id,
                "article_b_id": article_b_id,
            }
        }

        candidate_data = {
            "article_a_id": article_a_id,
            "article_b_id": article_b_id,
            "score": float(match["score"]),
            "text_score": float(match["text_score"]),
            "title_score": float(match["title_score"]),
            "summary_score": float(match["summary_score"]),
            "theme_score": float(match["theme_score"]),
            "time_score": float(match["time_score"]),
            "hours_difference": float(match["hours_difference"]),
            "shared_themes": match.get("shared_themes") or [],
            "match_method": match.get(
                "match_method",
                "theme_time_text_v2",
            ),
        }

        existing = await db.articlematchcandidate.find_unique(
            where=unique_filter
        )

        if existing:
            existing_status = normalize_enum_value(
                existing.review_status
            )

            # Обновляем оценки только у ещё не проверенных кандидатов.
            if existing_status == "pending":
                await db.articlematchcandidate.update(
                    where={"id": existing.id},
                    data=candidate_data,
                )
                updated += 1
            else:
                skipped += 1

            continue

        try:
            await db.articlematchcandidate.create(
                data=candidate_data
            )
            created += 1

        except UniqueViolationError:
            # Защита на случай одновременного сохранения одной пары.
            skipped += 1

    return {
        "article_id": article_id,
        "matches_found": len(matches),
        "created": created,
        "updated": updated,
        "skipped": skipped,
    }


async def get_match_candidates(
    db,
    review_status: str | None = None,
    skip: int = 0,
    take: int = 20,
) -> tuple[list, int]:
    """Получает кандидатов с пагинацией и фильтрацией по статусу."""

    where = {}

    if review_status:
        where["review_status"] = review_status

    include = {
        "article_a": {
            "include": {
                "feed": True,
                "themes": True,
            }
        },
        "article_b": {
            "include": {
                "feed": True,
                "themes": True,
            }
        },
        "event": True,
    }

    candidates, total = await asyncio.gather(
        db.articlematchcandidate.find_many(
            where=where,
            include=include,
            order={"created_at": "desc"},
            skip=skip,
            take=take,
        ),
        db.articlematchcandidate.count(where=where),
    )

    return candidates, total


async def _attach_articles_to_event(
    transaction,
    candidate,
) -> str:
    """
    Создаёт NewsEvent при необходимости и прикрепляет к нему обе статьи.

    Если статьи уже относятся к разным событиям, объединение запрещается.
    """

    article_a = candidate.article_a
    article_b = candidate.article_b

    if article_a is None or article_b is None:
        raise CandidateNotFoundError(
            "One or both candidate articles no longer exist"
        )

    article_ids = [
        candidate.article_a_id,
        candidate.article_b_id,
    ]

    # Проверяем, связаны ли статьи с уже существующими событиями.
    existing_links = await transaction.newseventarticle.find_many(
        where={
            "article_id": {
                "in": article_ids,
            }
        }
    )

    event_ids = {
        item.event_id
        for item in existing_links
    }

    # Не объединяем автоматически два уже существующих события.
    if len(event_ids) > 1:
        raise CandidateEventConflictError(
            "Articles are already linked to different news events"
        )

    if event_ids:
        event_id = next(iter(event_ids))

        event = await transaction.newsevent.find_unique(
            where={"id": event_id}
        )

        if event is None:
            raise CandidateEventConflictError(
                "Existing news event was not found"
            )

    else:
        # Если событие ещё не существует, создаём его.
        titles = [
            (get_value(article_a, "title") or "").strip(),
            (get_value(article_b, "title") or "").strip(),
        ]

        event_title = max(titles, key=len) or "Новостное событие"

        summaries = [
            (get_value(article_a, "summary") or "").strip(),
            (get_value(article_b, "summary") or "").strip(),
        ]

        summaries = [item for item in summaries if item]

        event_summary = (
            max(summaries, key=len)
            if summaries
            else None
        )

        event = await transaction.newsevent.create(
            data={
                "title": event_title,
                "summary": event_summary,
            }
        )

        event_id = event.id

    # Добавляем статьи, которых ещё нет в выбранном событии.
    linked_article_ids = {
        item.article_id
        for item in existing_links
        if item.event_id == event_id
    }

    for article_id in article_ids:
        if article_id in linked_article_ids:
            continue

        await transaction.newseventarticle.create(
            data={
                "event_id": event_id,
                "article_id": article_id,
                "match_score": candidate.score,
                "match_method": candidate.match_method,
                "review_status": "accepted",
            }
        )

    # Добавляем к событию темы обеих статей.
    article_theme_ids = set()

    for article in (article_a, article_b):
        for theme in get_value(article, "themes", []) or []:
            theme_id = get_value(theme, "id")

            if theme_id:
                article_theme_ids.add(theme_id)

    if article_theme_ids:
        existing_event_themes = (
            await transaction.newseventtheme.find_many(
                where={"event_id": event_id}
            )
        )

        linked_theme_ids = {
            item.theme_id
            for item in existing_event_themes
        }

        for theme_id in article_theme_ids - linked_theme_ids:
            await transaction.newseventtheme.create(
                data={
                    "event_id": event_id,
                    "theme_id": theme_id,
                }
            )

    return event_id


async def review_match_candidate(
    db,
    candidate_id: str,
    review_status: str,
    reviewer_id: str,
):
    """
    Проверяет кандидата.

    accepted — объединяет статьи в одно событие;
    related — сохраняет как связанные, но разные новости;
    rejected — отклоняет совпадение.

    Конфликты уникальности БД при параллельной модерации
    преобразуются в CandidateEventConflictError.
    """

    allowed_statuses = {"accepted", "related", "rejected"}

    if review_status not in allowed_statuses:
        raise ValueError("Invalid review status")

    reviewed_at = datetime.now(timezone.utc)

    try:
        # Все операции изменения состояния выполняются атомарно.
        async with db.tx() as transaction:

            candidate = await transaction.articlematchcandidate.find_unique(
                where={"id": candidate_id},
                include={
                    "article_a": {
                        "include": {"themes": True}
                    },
                    "article_b": {
                        "include": {"themes": True}
                    },
                },
            )

            if candidate is None:
                raise CandidateNotFoundError(
                    "Match candidate not found"
                )

            current_status = normalize_enum_value(
                candidate.review_status
            )

            if current_status != "pending":
                raise CandidateAlreadyReviewedError(
                    "Match candidate has already been reviewed"
                )

            event_id = None

            if review_status == "accepted":
                event_id = await _attach_articles_to_event(
                    transaction,
                    candidate,
                )

            # Условное обновление защищает от повторной проверки.
            updated = await transaction.articlematchcandidate.update_many(
                where={
                    "id": candidate_id,
                    "review_status": "pending",
                },
                data={
                    "review_status": review_status,
                    "event_id": event_id,
                    "reviewed_by_id": reviewer_id,
                    "reviewed_at": reviewed_at,
                },
            )

            if updated != 1:
                raise CandidateAlreadyReviewedError(
                    "Match candidate has already been reviewed"
                )

            result = await transaction.articlematchcandidate.find_unique(
                where={"id": candidate_id},
                include={
                    "article_a": {
                        "include": {
                            "feed": True,
                            "themes": True,
                        }
                    },
                    "article_b": {
                        "include": {
                            "feed": True,
                            "themes": True,
                        }
                    },
                    "event": True,
                },
            )

            return result

    except UniqueViolationError as exc:
        logger.warning(
            "Unique constraint conflict while reviewing candidate_id=%s",
            candidate_id,
        )

        raise CandidateEventConflictError(
            "One or more articles have already been assigned "
            "to another news event. Reload the candidate and try again."
        ) from exc


async def process_new_articles_for_matching(
    db,
    article_ids: list[str],
) -> dict:
    """
    Обрабатывает только новые статьи.

    Для каждой статьи запускает поиск публикаций
    из других источников и сохраняет найденные пары.
    Ошибка одной статьи не останавливает остальные.
    """

    unique_ids = list(dict.fromkeys(article_ids))

    summary = {
        "articles_processed": 0,
        "articles_failed": 0,
        "matches_found": 0,
        "candidates_created": 0,
        "candidates_updated": 0,
        "candidates_skipped": 0,
    }

    for article_id in unique_ids:
        try:
            result = await scan_and_save_candidates(
                db=db,
                article_id=article_id,
            )

            summary["articles_processed"] += 1
            summary["matches_found"] += result["matches_found"]
            summary["candidates_created"] += result["created"]
            summary["candidates_updated"] += result["updated"]
            summary["candidates_skipped"] += result["skipped"]

            logger.info(
                "Automatic matching completed: article_id=%s, "
                "matches=%s, created=%s",
                article_id,
                result["matches_found"],
                result["created"],
            )

        except Exception:
            summary["articles_failed"] += 1

            logger.exception(
                "Automatic matching failed for article_id=%s",
                article_id,
            )

    logger.info(
        "Automatic matching summary: %s",
        summary,
    )

    return summary
