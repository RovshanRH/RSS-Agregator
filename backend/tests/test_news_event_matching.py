
from datetime import datetime, timedelta, timezone

from app.services.news_event_matching_service import (
    calculate_match_score,
    jaccard_similarity,
    get_tokens,
)


def make_article(
    title,
    summary="",
    hours_ago=0,
    theme_ids=None,
):
    return {
        "title": title,
        "summary": summary,
        "published_at": (
            datetime.now(timezone.utc)
            - timedelta(hours=hours_ago)
        ),
        "themes": [
            {"id": theme_id}
            for theme_id in (theme_ids or [])
        ],
    }


def test_identical_titles_have_high_similarity():
    article_a = make_article(
        "Госдума приняла закон о налогообложении цифровых валют",
        theme_ids=["economy", "politics"],
    )

    article_b = make_article(
        "Госдума приняла закон о налогообложении цифровых валют",
        hours_ago=2,
        theme_ids=["economy", "politics"],
    )

    result = calculate_match_score(
        article_a,
        article_b,
    )

    assert result["score"] > 0.8
    assert result["text_score"] == 1.0
    assert "economy" in result["shared_theme_ids"]


def test_different_topics_have_no_theme_similarity():
    article_a = make_article(
        "Ученые открыли новую экзопланету",
        theme_ids=["science"],
    )

    article_b = make_article(
        "Хоккеисты сыграли финальный матч",
        theme_ids=["sport"],
    )

    result = calculate_match_score(
        article_a,
        article_b,
    )

    assert result["theme_score"] == 0.0
    assert result["shared_theme_ids"] == []


def test_time_similarity_decreases():
    article_a = make_article(
        "Госдума приняла новый закон",
        theme_ids=["politics"],
    )

    recent_article = make_article(
        "Госдума приняла новый закон",
        hours_ago=1,
        theme_ids=["politics"],
    )

    old_article = make_article(
        "Госдума приняла новый закон",
        hours_ago=60,
        theme_ids=["politics"],
    )

    recent_score = calculate_match_score(
        article_a,
        recent_article,
    )

    old_score = calculate_match_score(
        article_a,
        old_article,
    )

    assert recent_score["time_score"] > old_score["time_score"]


def test_jaccard_similarity():
    a = {"госдума", "закон", "налогообложение"}
    b = {"госдума", "закон", "бюджет"}

    score = jaccard_similarity(a, b)

    assert round(score, 2) == 0.5


def test_stop_words_are_removed():
    tokens = get_tokens(
        "Госдума приняла новый закон о цифровых валютах"
    )

    assert "о" not in tokens
    assert "госдума" in tokens
    assert "закон" in tokens


def test_articles_without_shared_themes_can_match():
    article_a = make_article(
        "Госдума приняла закон о налогообложении цифровых валют",
        theme_ids=["politics"],
    )

    article_b = make_article(
        "Госдума приняла закон о налогообложении цифровых валют",
        hours_ago=2,
        theme_ids=[],
    )

    result = calculate_match_score(
        article_a,
        article_b,
    )

    assert result["text_score"] == 1.0
    assert result["theme_score"] == 0.0
    assert result["score"] > 0.8


def test_articles_without_themes_can_be_compared():
    article_a = make_article(
        "Правительство объявило о новых мерах поддержки бизнеса",
    )

    article_b = make_article(
        "Правительство объявило о новых мерах поддержки бизнеса",
        hours_ago=1,
    )

    result = calculate_match_score(
        article_a,
        article_b,
    )

    assert result["text_score"] == 1.0
    assert result["theme_score"] == 0.0
    assert result["score"] > 0.8


def test_tokens_normalize_russian_word_forms():
    tokens_a = get_tokens("Рост доли рубля")
    tokens_b = get_tokens("Рост доли рублей")

    assert "рубль" in tokens_a
    assert "рубль" in tokens_b


def test_similar_titles_with_different_word_forms():
    article_a = make_article(
        "Рост доли рубля во внешней торговле России"
    )

    article_b = make_article(
        "Доля рублевых расчетов во внешней торговле России выросла",
        hours_ago=1,
    )

    result = calculate_match_score(
        article_a,
        article_b,
    )

    assert result["text_score"] > 0
