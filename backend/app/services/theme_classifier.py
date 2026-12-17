
import html
import re
from functools import lru_cache
from typing import Any

from pymorphy3 import MorphAnalyzer


# Создаём анализатор один раз, а не для каждой статьи.
@lru_cache(maxsize=1)
def _get_morph() -> MorphAnalyzer:
    return MorphAnalyzer(lang="ru")


# Русские и английские слова, а также числа.
TOKEN_RE = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)

# Убираем HTML-разметку из RSS-анонсов.
HTML_TAG_RE = re.compile(r"<[^>]+>")


def _get_value(obj: Any, field: str, default=None):
    """
    Поддерживает как Prisma-модели, так и обычные словари.
    """
    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


@lru_cache(maxsize=50000)
def _lemmatize_word(word: str) -> str:
    """
    Приводит слово к начальной форме.

    Примеры:
    ставку -> ставка
    ставкой -> ставка
    ученых -> ученый
    """
    word = word.lower().replace("ё", "е")

    # Английские слова и числа оставляем без морфологического анализа.
    if not re.search(r"[а-я]", word):
        return word

    try:
        parsed = _get_morph().parse(word)

        if parsed:
            return parsed[0].normal_form.lower().replace("ё", "е")

    except (ValueError, IndexError):
        pass

    return word


def _normalize_text(text: str | None) -> tuple[str, ...]:
    """
    Очищает текст и возвращает последовательность нормализованных слов.
    """
    if not text:
        return ()

    text = html.unescape(text)
    text = HTML_TAG_RE.sub(" ", text)

    words = TOKEN_RE.findall(text)

    return tuple(_lemmatize_word(word) for word in words)


def _contains_phrase(
    text_tokens: tuple[str, ...],
    phrase_tokens: tuple[str, ...],
) -> bool:
    """
    Проверяет наличие слова или словосочетания.

    Поиск выполняется по целым токенам, а не по подстрокам.
    """
    if not phrase_tokens or len(phrase_tokens) > len(text_tokens):
        return False

    phrase_length = len(phrase_tokens)

    for index in range(len(text_tokens) - phrase_length + 1):
        if text_tokens[index:index + phrase_length] == phrase_tokens:
            return True

    return False


def classify_article(
    title: str,
    summary: str | None,
    themes: list,
) -> list[str]:
    """
    Определяет темы статьи по заголовку и описанию.

    Правила:
    1. Совпадение с ключевым словом в заголовке достаточно.
    2. Для совпадений только в описании требуется:
       - одна совпавшая фраза из нескольких слов;
       - либо два разных однословных ключевых слова.

    Возвращает список ID найденных тем.
    """
    title_tokens = _normalize_text(title)
    summary_tokens = _normalize_text(summary)

    result = []

    for theme in themes:
        theme_id = _get_value(theme, "id")
        keywords = _get_value(theme, "keywords", []) or []

        if not theme_id or not keywords:
            continue

        # Каждое ключевое слово также приводим к нормальной форме.
        normalized_keywords = set()

        for keyword in keywords:
            if not isinstance(keyword, str) or not keyword.strip():
                continue

            keyword_tokens = _normalize_text(keyword)

            if keyword_tokens:
                normalized_keywords.add(keyword_tokens)

        if not normalized_keywords:
            continue

        title_matches = set()
        summary_matches = set()

        for keyword_tokens in normalized_keywords:
            if _contains_phrase(title_tokens, keyword_tokens):
                title_matches.add(keyword_tokens)

            elif _contains_phrase(summary_tokens, keyword_tokens):
                summary_matches.add(keyword_tokens)

        # Одно совпадение в заголовке достаточно.
        if title_matches:
            result.append(theme_id)
            continue

        # В описании одно словосочетание из нескольких слов
        # или два отдельных ключевых слова считаются достаточными.
        summary_score = sum(
            2 if len(keyword) > 1 else 1
            for keyword in summary_matches
        )

        if summary_score >= 2:
            result.append(theme_id)

    return result
