
import asyncio
import csv
import sys
from pathlib import Path

from prisma import Prisma

from app.services.news_event_matching_service import (
    find_similar_articles,
)

# Добавляем backend в пути поиска Python.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# Количество исходных статей для общей проверки.
# None — проверить все статьи.
MAX_ARTICLES = 100

# Параметры сопоставления.
WINDOW_HOURS = 72

MIN_SCORE = 0.40
MIN_TEXT_SCORE = 0.08

CANDIDATE_LIMIT = 100

# Отдельная проверка конкретной новости.
SEARCH_TITLE = "Решетников отметил рост доли рубля"

OUTPUT_FILE = "news_event_candidates.csv"


async def main():
    db = Prisma()
    await db.connect()

    try:
        # --------------------------------------------------
        # 1. Проверяем конкретную новость про долю рубля.
        # --------------------------------------------------

        articles_by_title = await db.article.find_many(
            where={
                "title": {
                    "contains": SEARCH_TITLE,
                }
            },
            include={
                "themes": True,
                "feed": True,
            },
        )

        print("\n=== ПРОВЕРКА СТАТЕЙ ПРО ДОЛЮ РУБЛЯ ===")

        if not articles_by_title:
            print("Статьи с таким фрагментом заголовка не найдены.")

        for article in articles_by_title:
            source_name = (
                article.feed.title
                if article.feed
                else "Неизвестный источник"
            )

            print("\n" + "-" * 60)
            print(f"ID: {article.id}")
            print(f"Заголовок: {article.title}")
            print(f"Источник: {source_name}")
            print(f"Feed ID: {article.feed_id}")
            print(f"Дата: {article.published_at}")

            print(
                "Темы:",
                [
                    {"id": theme.id, "name": theme.name}
                    for theme in article.themes
                ],
            )

            matches = await find_similar_articles(
                db=db,
                article_id=article.id,
                window_hours=WINDOW_HOURS,
                min_score=MIN_SCORE,
                min_text_score=MIN_TEXT_SCORE,
                limit=CANDIDATE_LIMIT,
            )

            print(f"Найдено совпадений: {len(matches)}")

            for match in matches[:5]:
                print(
                    f"\nОценка: {match['score']:.3f}"
                    f"\nИсточник: {match['source']}"
                    f"\nЗаголовок: {match['title']}"
                )

        # --------------------------------------------------
        # 2. Загружаем статьи для общей проверки.
        # --------------------------------------------------

        query_params = {
            "order": {
                "published_at": "desc",
            },
            "include": {
                "feed": True,
                "themes": True,
            },
        }

        if MAX_ARTICLES is not None:
            query_params["take"] = MAX_ARTICLES

        articles = await db.article.find_many(**query_params)

        if not articles:
            print("\nСтатьи для общей проверки не найдены.")
            return

        print("\n" + "=" * 60)
        print("НАЧИНАЕМ ОБЩУЮ ПРОВЕРКУ")
        print("=" * 60)

        pairs = {}

        # --------------------------------------------------
        # 3. Ищем похожие статьи для каждой исходной статьи.
        # --------------------------------------------------

        for index, article in enumerate(articles, start=1):

            matches = await find_similar_articles(
                db=db,
                article_id=article.id,
                window_hours=WINDOW_HOURS,
                min_score=MIN_SCORE,
                min_text_score=MIN_TEXT_SCORE,
                limit=CANDIDATE_LIMIT,
            )

            source_feed = article.feed

            source_name = (
                source_feed.title
                if source_feed
                else "Неизвестный источник"
            )

            print(
                f"\n[{index}/{len(articles)}] "
                f"{source_name}: {article.title[:70]}"
            )

            print(f"Найдено совпадений: {len(matches)}")

            for match in matches:

                # Не сохраняем одну и ту же пару дважды.
                pair_key = tuple(
                    sorted([
                        article.id,
                        match["article_id"],
                    ])
                )

                if pair_key in pairs:
                    continue

                pairs[pair_key] = {
                    "article_id": article.id,
                    "article_title": article.title,
                    "article_source": source_name,
                    "article_link": article.link,

                    "candidate_id": match["article_id"],
                    "candidate_title": match["title"],
                    "candidate_source": match["source"],
                    "candidate_link": match["link"],

                    "score": match["score"],
                    "text_score": match["text_score"],
                    "title_score": match.get("title_score", 0),
                    "summary_score": match.get("summary_score", 0),
                    "theme_score": match["theme_score"],
                    "time_score": match["time_score"],

                    "shared_themes": ", ".join(
                        match["shared_themes"]
                    ),

                    "match_method": match["match_method"],
                }

        # --------------------------------------------------
        # 4. Сортируем и сохраняем результаты в CSV.
        # --------------------------------------------------

        fieldnames = [
            "article_id",
            "article_title",
            "article_source",
            "article_link",
            "candidate_id",
            "candidate_title",
            "candidate_source",
            "candidate_link",
            "score",
            "text_score",
            "theme_score",
            "title_score",
            "summary_score",
            "time_score",
            "shared_themes",
            "match_method",
        ]

        sorted_pairs = sorted(
            pairs.values(),
            key=lambda item: item["score"],
            reverse=True,
        )

        with open(
            OUTPUT_FILE,
            "w",
            encoding="utf-8-sig",
            newline="",
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames,
            )

            writer.writeheader()
            writer.writerows(sorted_pairs)

        # --------------------------------------------------
        # 5. Выводим итог.
        # --------------------------------------------------

        print("\n" + "=" * 60)
        print("ПОИСК КАНДИДАТОВ ЗАВЕРШЁН")
        print("=" * 60)

        print(f"Проверено исходных статей: {len(articles)}")
        print(f"Найдено уникальных пар: {len(sorted_pairs)}")
        print(f"Результат сохранён: {OUTPUT_FILE}")

        if sorted_pairs:
            print("\nПервые 5 совпадений:")

            for item in sorted_pairs[:5]:
                print(
                    f"\nОценка: {item['score']:.3f}"
                    f"\n{item['article_source']}: "
                    f"{item['article_title']}"
                    f"\n{item['candidate_source']}: "
                    f"{item['candidate_title']}"
                    f"\nОбщие темы: {item['shared_themes']}"
                )
        else:
            print(
                "\nПодходящих пар пока нет. "
                "Нужно проверить настройки сопоставления."
            )

    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
