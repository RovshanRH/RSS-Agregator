
from types import SimpleNamespace

from app.services.theme_classifier import (
    classify_article,
    classify_article_with_details,
)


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


def test_bank_operation_is_not_medicine():
    themes = [
        {
            "id": "medicine",
            "name": "Медицина",
            "keywords": [
                "вакцина",
                "хирургическая операция",
                "лекарственный препарат",
            ],
        }
    ]

    result = classify_article(
        title="ЕС запретит операции с банком",
        summary="",
        themes=themes,
    )

    assert result == []


def test_scientists_news_is_science():
    themes = [
        {
            "id": "science",
            "name": "Наука",
            "keywords": [
                "учёный",
                "научное исследование",
            ],
        }
    ]

    result = classify_article(
        title="Ученые установили, из чего был сделан Ноев ковчег",
        summary="",
        themes=themes,
    )

    assert result == ["science"]


def test_classifier_shows_matched_keyword():
    themes = [
        {
            "id": "economy",
            "name": "Экономика",
            "keywords": [
                "инфляция",
                "ключевая ставка",
            ],
        }
    ]

    result = classify_article_with_details(
        title="ЦБ сообщил о росте инфляции",
        summary="",
        themes=themes,
    )

    economy = next(
        item
        for item in result
        if item["theme_name"] == "Экономика"
    )

    assert economy["selected"] is True
    assert "инфляция" in economy["matched_title_keywords"]


def test_one_summary_keyword_is_not_enough():
    themes = [
        {
            "id": "economy",
            "name": "Экономика",
            "keywords": [
                "инфляция",
                "бюджет",
            ],
        }
    ]

    result = classify_article_with_details(
        title="Новости дня",
        summary="Обсуждается инфляция.",
        themes=themes,
    )

    economy = result[0]

    assert economy["selected"] is False
    assert economy["summary_score"] == 1


def test_overlapping_keywords_do_not_inflate_summary_score():
    themes = [
        {
            "id": "politics",
            "name": "Политика",
            "keywords": [
                "мид",
                "глава мид",
                "переговоры",
            ],
        }
    ]

    result = classify_article_with_details(
        title="Новости дня",
        summary="Глава МИД обсудил переговоры",
        themes=themes,
    )

    politics = result[0]

    assert politics["selected"] is True
    assert politics["summary_score"] == 2
