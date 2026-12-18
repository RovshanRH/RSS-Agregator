
import logging
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

import pymorphy3

from app.services.theme_classifier import _normalize_text


logger = logging.getLogger(__name__)


# Настройки поиска
DEFAULT_WINDOW_HOURS = 72

# Минимальная итоговая оценка
DEFAULT_MIN_SCORE = 0.40

# Минимальное текстовое сходство
DEFAULT_MIN_TEXT_SCORE = 0.08

# Размер одной страницы при загрузке кандидатов из БД
DEFAULT_CANDIDATE_LIMIT = 100


STOP_WORDS = {
    "и", "в", "во", "на", "с", "со", "по",
    "к", "ко", "из", "за", "от", "до",
    "для", "о", "об", "при", "а", "но",
    "или", "это", "как", "что", "который",
    "быть", "его", "ее", "их", "мы", "они",
    "он", "она", "этот", "тот", "такой",
    "уже", "также", "после", "перед",
    "год", "года", "году", "лет",
    "весь", "свой", "сам", "мочь",
    "новый", "первый", "второй",
    "хороший", "главный", "такой",
}


morph = pymorphy3.MorphAnalyzer()


def get_value(obj: Any, field: str, default=None):
    """
    Получает значение из Prisma-модели или словаря.
    """
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


@lru_cache(maxsize=50000)
def normalize_word(word: str) -> str:
    """
    Приводит слово к начальной форме.

    Защита от некоторых ошибок морфологического анализатора:
    если слово ошибочно распознано как инфинитив,
    сохраняем исходную форму.
    """
    parsed = morph.parse(word)

    if not parsed:
        return word

    best = parsed[0]

    # Если слово распознано как фамилия, имя,
    # географическое название или организация,
    # предпочитаем соответствующий вариант разбора.
    proper_tags = {"Name", "Surn", "Patr", "Geox", "Orgn"}

    for variant in parsed:
        tags = set(str(variant.tag).split(","))

        if tags & proper_tags:
            return variant.normal_form

    # Защита от превращения фамилий и неизвестных слов
    # в странные глагольные формы.
    if "INFN" in str(best.tag):
        if not word.endswith(("ть", "ти", "чь")):
            return word

    return best.normal_form


def get_tokens(text: str | None) -> set[str]:
    """
    Нормализует текст, удаляет стоп-слова
    и приводит слова к начальной форме.
    """
    if not text:
        return set()

    normalized_tokens = _normalize_text(text)

    result = set()

    for token in normalized_tokens:
        token = token.strip().lower()

        if not token:
            continue

        if token in STOP_WORDS:
            continue

        if len(token) <= 1:
            continue

        # Не используем отдельные числа и годы:
        # они часто создают ложные совпадения.
        if re.fullmatch(r"\d+", token):
            continue

        lemma = normalize_word(token)

        if lemma in STOP_WORDS:
            continue

        if len(lemma) <= 1:
            continue

        result.add(lemma)

    return result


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

    if not union:
        return 0.0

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
    if value is None:
        raise ValueError(
            "У статьи отсутствует published_at"
        )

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
    75% — текстовое сходство.
    10% — сходство тем.
    15% — временная близость.
    """

    if window_hours <= 0:
        raise ValueError(
            "window_hours должен быть больше нуля"
        )

    title_a = get_value(article_a, "title", "") or ""
    title_b = get_value(article_b, "title", "") or ""

    summary_a = get_value(article_a, "summary", "") or ""
    summary_b = get_value(article_b, "summary", "") or ""

    # 1. Сходство заголовков
    title_tokens_a = get_tokens(title_a)
    title_tokens_b = get_tokens(title_b)

    title_similarity = jaccard_similarity(
        title_tokens_a,
        title_tokens_b,
    )

    # 2. Сходство описаний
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
        # Если описание отсутствует хотя бы у одной статьи,
        # сравниваем только заголовки.
        summary_similarity = 0.0
        text_score = title_similarity

    # 3. Сходство тематик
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

    # 4. Временная близость
    date_a = normalize_datetime(
        get_value(article_a, "published_at")
    )

    date_b = normalize_datetime(
        get_value(article_b, "published_at")
    )

    hours_difference = abs(
        (date_a - date_b).total_seconds()
    ) / 3600

    time_score = max(
        0.0,
        1.0 - hours_difference / window_hours,
    )

    # 5. Итоговая оценка
    final_score = (
        0.75 * text_score
        + 0.10 * theme_score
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
    Находит похожие статьи из других источников.

    Использует постраничную загрузку кандидатов,
    чтобы не ограничиваться произвольными первыми 100 статьями.

    Ничего не записывает и не удаляет в базе данных.
    """

    if window_hours <= 0:
        raise ValueError(
            "window_hours должен быть больше нуля"
        )

    if limit <= 0:
        raise ValueError(
            "limit должен быть больше нуля"
        )

    # 1. Получаем исходную статью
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

    published_at = normalize_datetime(
        get_value(article, "published_at")
    )

    source_title = get_value(article, "title", "") or ""
    source_summary = get_value(article, "summary", "") or ""

    logger.info(
        "Поиск совпадений для статьи: id=%s, title=%s, "
        "summary_length=%s, themes=%s",
        article_id,
        source_title,
        len(source_summary),
        get_theme_ids(article),
    )

    # 2. Формируем временной диапазон
    date_from = published_at - timedelta(
        hours=window_hours
    )

    date_to = published_at + timedelta(
        hours=window_hours
    )

    # 3. Загружаем кандидатов постранично
    results = []

    offset = 0
    total_candidates = 0

    while True:
        candidates = await db.article.find_many(
            where={
                "id": {
                    "not": article_id,
                },
                "feed_id": {
                    "not": get_value(article, "feed_id"),
                },
                "published_at": {
                    "gte": date_from,
                    "lte": date_to,
                },
            },
            include={
                "themes": True,
                "feed": True,
            },
            order={
                "published_at": "asc",
            },
            skip=offset,
            take=limit,
        )

        if not candidates:
            break

        total_candidates += len(candidates)

        logger.debug(
            "Загружена страница кандидатов: offset=%s, count=%s",
            offset,
            len(candidates),
        )

        # 4. Рассчитываем оценки
        for candidate in candidates:
            try:
                scores = calculate_match_score(
                    article,
                    candidate,
                    window_hours=window_hours,
                )

            except (ValueError, TypeError) as error:
                logger.warning(
                    "Не удалось рассчитать оценку статьи %s: %s",
                    get_value(candidate, "id"),
                    error,
                )
                continue

            # Не пропускаем статьи без достаточного
            # текстового сходства.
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

            shared_theme_ids = set(
                scores["shared_theme_ids"]
            )

            shared_themes = [
                get_value(theme, "name")
                for theme in candidate_themes
                if get_value(theme, "id") in shared_theme_ids
            ]

            results.append({
                "article_id": get_value(candidate, "id"),
                "title": get_value(candidate, "title"),
                "link": get_value(candidate, "link"),
                "source": (
                    get_value(candidate_feed, "title")
                    or get_value(candidate_feed, "name")
                    or "Неизвестный источник"
                ),
                "published_at": get_value(
                    candidate,
                    "published_at",
                ),
                "score": scores["score"],
                "text_score": scores["text_score"],
                "title_score": scores["title_score"],
                "summary_score": scores["summary_score"],
                "theme_score": scores["theme_score"],
                "time_score": scores["time_score"],
                "hours_difference": scores["hours_difference"],
                "shared_themes": shared_themes,
                "match_method": "theme_time_text_v2",
            })

        offset += len(candidates)

        # Последняя страница загружена
        if len(candidates) < limit:
            break

    # 5. Сортируем совпадения по итоговой оценке
    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    logger.info(
        "Поиск завершен: source_id=%s, "
        "проверено кандидатов=%s, найдено совпадений=%s",
        article_id,
        total_candidates,
        len(results),
    )

    return results
