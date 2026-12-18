
from datetime import datetime, timedelta, timezone
from typing import Any

from app.services.theme_classifier import _normalize_text


# Максимальный временной интервал между публикациями.
DEFAULT_WINDOW_HOURS = 72

# Минимальная оценка для показа кандидата.
DEFAULT_MIN_SCORE = 0.40

# Минимальное текстовое сходство.
# Совпадения только по тематике и времени недостаточно.
DEFAULT_MIN_TEXT_SCORE = 0.08

# Ограничиваем количество кандидатов для одной статьи.
DEFAULT_CANDIDATE_LIMIT = 100


STOP_WORDS = {
    "и", "в", "во", "на", "с", "со", "по",
    "к", "ко", "из", "за", "от", "до",
    "для", "о", "об", "при", "а", "но",
    "или", "это", "как", "что", "который",
    "быть", "его", "ее", "их", "мы", "они",
    "он", "она", "этот", "тот", "такой",
    "уже", "также", "после", "перед",
}


def get_value(obj: Any, field: str, default=None):
    """
    Получает значение из Prisma-модели или словаря.
    """
    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


def get_tokens(text: str | None) -> set[str]:
    """
    Нормализует текст и удаляет распространённые служебные слова.
    """
    if not text:
        return set()

    return {
        token
        for token in _normalize_text(text)
        if token not in STOP_WORDS and len(token) > 1
    }


def jaccard_similarity(
    tokens_a: set[str],
    tokens_b: set[str],
) -> float:
    """
    Рассчитывает сходство двух наборов слов.
    """
    if not tokens_a or not tokens_b:
        return 0.0

    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b

    return len(intersection) / len(union)


def get_theme_ids(article: Any) -> set[str]:
    """
    Получает ID тем статьи.
    """
    themes = get_value(article, "themes", []) or []

    return {
        get_value(theme, "id")
        for theme in themes
        if get_value(theme, "id")
    }


def normalize_datetime(value: datetime) -> datetime:
    """
    Приводит дату к UTC.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def calculate_match_score(
    article_a: Any,
    article_b: Any,
    window_hours: int = DEFAULT_WINDOW_HOURS,
) -> dict:
    """
    Рассчитывает сходство двух статей.

    Формула:
    65% — текстовое сходство.
    20% — сходство тем.
    15% — временная близость.
    """

    title_a = get_value(article_a, "title", "") or ""
    title_b = get_value(article_b, "title", "") or ""

    summary_a = get_value(article_a, "summary", "") or ""
    summary_b = get_value(article_b, "summary", "") or ""

    # 1. Сходство заголовков.
    title_similarity = jaccard_similarity(
        get_tokens(title_a),
        get_tokens(title_b),
    )

    # 2. Сходство описаний.
    summary_tokens_a = get_tokens(summary_a)
    summary_tokens_b = get_tokens(summary_b)

    if summary_tokens_a and summary_tokens_b:
        summary_similarity = jaccard_similarity(
            summary_tokens_a,
            summary_tokens_b,
        )

        text_score = (
            0.75 * title_similarity
            + 0.25 * summary_similarity
        )
    else:
        summary_similarity = 0.0
        text_score = title_similarity

    # 3. Сходство тематик.
    themes_a = get_theme_ids(article_a)
    themes_b = get_theme_ids(article_b)

    shared_theme_ids = themes_a & themes_b

    if themes_a and themes_b:
        theme_score = (
            len(shared_theme_ids)
            / min(len(themes_a), len(themes_b))
        )
    else:
        theme_score = 0.0

    # 4. Близость дат публикации.
    date_a = normalize_datetime(
        get_value(article_a, "published_at")
    )

    date_b = normalize_datetime(
        get_value(article_b, "published_at")
    )

    hours_difference = abs(
        (date_a - date_b).total_seconds()
    ) / 3600

    if window_hours <= 0:
        raise ValueError("window_hours должен быть больше нуля")

    time_score = max(
        0.0,
        1.0 - hours_difference / window_hours,
    )

    # 5. Итоговая оценка.
    final_score = (
        0.65 * text_score
        + 0.20 * theme_score
        + 0.15 * time_score
    )

    return {
        "score": round(final_score, 4),
        "text_score": round(text_score, 4),
        "title_score": round(title_similarity, 4),
        "summary_score": round(summary_similarity, 4),
        "theme_score": round(theme_score, 4),
        "time_score": round(time_score, 4),
        "hours_difference": round(hours_difference, 2),
        "shared_theme_ids": sorted(shared_theme_ids),
    }


async def find_similar_articles(
    db,
    article_id: str,
    window_hours: int = DEFAULT_WINDOW_HOURS,
    min_score: float = DEFAULT_MIN_SCORE,
    min_text_score: float = DEFAULT_MIN_TEXT_SCORE,
    limit: int = DEFAULT_CANDIDATE_LIMIT,
) -> list[dict]:
    """
    Находит похожие статьи в базе.

    Только поиск: ничего не записывает и не удаляет.
    """

    article = await db.article.find_unique(
        where={"id": article_id},
        include={
            "themes": True,
            "feed": True,
        },
    )

    if not article:
        raise ValueError(
            f"Статья с ID {article_id} не найдена"
        )

    article_theme_ids = get_theme_ids(article)

    if not article_theme_ids:
        return []

    published_at = normalize_datetime(
        article.published_at
    )

    date_from = published_at - timedelta(
        hours=window_hours
    )

    date_to = published_at + timedelta(
        hours=window_hours
    )

    # Ищем статьи из других источников,
    # опубликованные в подходящий период
    # и имеющие хотя бы одну общую тему.
    candidates = await db.article.find_many(
        where={
            "id": {
                "not": article.id,
            },
            "feed_id": {
                "not": article.feed_id,
            },
            "published_at": {
                "gte": date_from,
                "lte": date_to,
            },
            "themes": {
                "some": {
                    "id": {
                        "in": list(article_theme_ids),
                    }
                }
            },
        },
        include={
            "themes": True,
            "feed": True,
        },
        take=limit,
    )

    results = []

    for candidate in candidates:

        scores = calculate_match_score(
            article,
            candidate,
            window_hours=window_hours,
        )

        # Не предлагаем статьи без реального
        # текстового пересечения.
        if scores["text_score"] < min_text_score:
            continue

        if scores["score"] < min_score:
            continue

        candidate_feed = get_value(
            candidate,
            "feed",
        )

        candidate_themes = get_value(
            candidate,
            "themes",
            [],
        ) or []

        results.append({
            "article_id": candidate.id,
            "title": candidate.title,
            "link": candidate.link,
            "source": get_value(
                candidate_feed,
                "title",
                "Неизвестный источник",
            ),
            "published_at": candidate.published_at,
            "score": scores["score"],
            "text_score": scores["text_score"],
            "theme_score": scores["theme_score"],
            "time_score": scores["time_score"],
            "shared_themes": [
                get_value(theme, "name")
                for theme in candidate_themes
                if get_value(theme, "id")
                in scores["shared_theme_ids"]
            ],
            "match_method": "theme_time_text_v1",
        })

    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return results
