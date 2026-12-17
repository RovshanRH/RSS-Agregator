
from types import SimpleNamespace

from app.services.theme_classifier import classify_article


def test_classifies_economy_by_title():
    themes = [
        SimpleNamespace(
            id="economy",
            name="Экономика",
            keywords=["ключевая ставка", "инфляция", "центробанк"],
        )
    ]

    result = classify_article(
        title="Центробанк повысил ключевую ставку",
        summary=None,
        themes=themes,
    )

    assert result == ["economy"]


def test_classifies_economy_by_summary():
    themes = [
        SimpleNamespace(
            id="economy",
            name="Экономика",
            keywords=["инфляция", "ввп", "бюджет"],
        )
    ]

    result = classify_article(
        title="Новые данные за квартал",
        summary="Экономисты сообщили об инфляции и росте ВВП.",
        themes=themes,
    )

    assert result == ["economy"]


def test_article_can_have_multiple_themes():
    themes = [
        SimpleNamespace(
            id="economy",
            name="Экономика",
            keywords=["ключевая ставка"],
        ),
        SimpleNamespace(
            id="politics",
            name="Политика",
            keywords=["правительство"],
        ),
    ]

    result = classify_article(
        title="Правительство обсудило ключевую ставку",
        summary=None,
        themes=themes,
    )

    assert set(result) == {"economy", "politics"}


def test_does_not_match_partial_word():
    themes = [
        SimpleNamespace(
            id="economy",
            name="Экономика",
            keywords=["ставка"],
        )
    ]

    result = classify_article(
        title="Уставка оборудования завершена",
        summary=None,
        themes=themes,
    )

    assert result == []


def test_empty_keywords_return_no_themes():
    themes = [
        SimpleNamespace(
            id="economy",
            name="Экономика",
            keywords=[],
        )
    ]

    result = classify_article(
        title="Центробанк изменил ставку",
        summary="Информация о денежно-кредитной политике.",
        themes=themes,
    )

    assert result == []
