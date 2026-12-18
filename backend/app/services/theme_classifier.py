
import html
import re
from functools import lru_cache
from typing import Any

from pymorphy3 import MorphAnalyzer


# Создаём анализатор один раз.
@lru_cache(maxsize=1)
def _get_morph() -> MorphAnalyzer:
    return MorphAnalyzer(lang="ru")


TOKEN_RE = re.compile(
    r"[a-zа-яё0-9]+",
    re.IGNORECASE,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")


def _get_value(obj: Any, field: str, default=None):
    """
    Поддерживает Prisma-модели и обычные словари.
    """
    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


@lru_cache(maxsize=50000)
def _lemmatize_word(word: str) -> str:
    """
    Приводит слово к начальной форме.
    Например:
    ставку -> ставка
    ученых -> ученый
    """
    word = word.lower().replace("ё", "е")

    # Английские слова и числа не анализируем.
    if not re.search(r"[а-я]", word):
        return word

    try:
        parsed = _get_morph().parse(word)

        if parsed:
            return (
                parsed[0]
                .normal_form
                .lower()
                .replace("ё", "е")
            )

    except (ValueError, IndexError):
        pass

    return word


def _normalize_text(text: str | None) -> tuple[str, ...]:
    """
    Очищает текст и возвращает нормализованные слова.
    """
    if not text:
        return ()

    text = html.unescape(text)
    text = HTML_TAG_RE.sub(" ", text)

    words = TOKEN_RE.findall(text)

    return tuple(
        _lemmatize_word(word)
        for word in words
    )


def _contains_phrase(
    text_tokens: tuple[str, ...],
    phrase_tokens: tuple[str, ...],
) -> bool:
    """
    Проверяет наличие слова или словосочетания
    по целым токенам.
    """
    if not phrase_tokens:
        return False

    if len(phrase_tokens) > len(text_tokens):
        return False

    phrase_length = len(phrase_tokens)

    for index in range(
        len(text_tokens) - phrase_length + 1
    ):
        if (
            text_tokens[index:index + phrase_length]
            == phrase_tokens
        ):
            return True

    return False


def classify_article_with_details(
    title: str,
    summary: str | None,
    themes: list,
) -> list[dict[str, Any]]:
    """
    Определяет темы и объясняет, какие ключевые слова
    привели к совпадению.

    Правила:
    1. Одного совпадения в заголовке достаточно.
    2. В описании требуется:
       - одна фраза из нескольких слов;
       - либо два разных однословных ключевых слова.

    Возвращает диагностическую информацию по каждой теме.
    """

    title_tokens = _normalize_text(title)
    summary_tokens = _normalize_text(summary)

    results = []

    for theme in themes:
        theme_id = _get_value(theme, "id")
        theme_name = _get_value(theme, "name", str(theme_id))

        keywords = _get_value(
            theme,
            "keywords",
            [],
        ) or []

        if not theme_id or not keywords:
            continue

        # Нормализованные ключи.
        # Одинаковые словоформы не считаются разными ключами.
        normalized_keywords = {}

        for keyword in keywords:
            if (
                not isinstance(keyword, str)
                or not keyword.strip()
            ):
                continue

            keyword_tokens = _normalize_text(keyword)

            if keyword_tokens:
                normalized_keywords.setdefault(
                    keyword_tokens,
                    keyword.strip(),
                )

        title_matches = []
        summary_matches = []

        for keyword_tokens, original_keyword in (
            normalized_keywords.items()
        ):
            if _contains_phrase(
                title_tokens,
                keyword_tokens,
            ):
                title_matches.append(original_keyword)

            elif _contains_phrase(
                summary_tokens,
                keyword_tokens,
            ):
                summary_matches.append(original_keyword)

        # Несколько слов в одной фразе дают 2 балла.
        # Однословное совпадение даёт 1 балл.
        multiword_matches = [
            keyword
            for keyword in summary_matches
            if len(_normalize_text(keyword)) > 1
        ]

        singleword_matches = {
            keyword
            for keyword in summary_matches
            if len(_normalize_text(keyword)) == 1
        }

        summary_score = max(
            2 if multiword_matches else 0,
            min(len(singleword_matches), 2),
        )

        selected = (
            bool(title_matches)
            or summary_score >= 2
        )

        if title_matches:
            reason = "Совпадение в заголовке"
        elif summary_score >= 2:
            reason = "Достаточно совпадений в описании"
        elif summary_matches:
            reason = "Недостаточно совпадений в описании"
        else:
            reason = "Совпадений не найдено"

        results.append({
            "theme_id": theme_id,
            "theme_name": theme_name,
            "selected": selected,
            "matched_title_keywords": title_matches,
            "matched_summary_keywords": summary_matches,
            "summary_score": summary_score,
            "reason": reason,
        })

    return results


def classify_article(
    title: str,
    summary: str | None,
    themes: list,
) -> list[str]:
    """
    Основная функция классификации.

    Сохраняет прежний формат результата:
    список ID найденных тем.
    """

    details = classify_article_with_details(
        title=title,
        summary=summary,
        themes=themes,
    )

    return [
        item["theme_id"]
        for item in details
        if item["selected"]
    ]
