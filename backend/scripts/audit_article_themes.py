
import asyncio
import csv

from prisma import Prisma

from app.services.theme_classifier import (
    classify_article_with_details,
)


BATCH_SIZE = 200


async def main():
    db = Prisma()
    await db.connect()

    try:
        themes = await db.theme.find_many()

        if not themes:
            print("Темы не найдены.")
            return

        theme_by_id = {
            theme.id: theme.name
            for theme in themes
        }

        audit_rows = []
        suggestion_rows = []

        offset = 0
        processed = 0

        while True:
            articles = await db.article.find_many(
                skip=offset,
                take=BATCH_SIZE,
                order={"id": "asc"},
                include={"themes": True},
            )

            if not articles:
                break

            for article in articles:
                details = classify_article_with_details(
                    title=article.title,
                    summary=article.summary,
                    themes=themes,
                )

                details_by_id = {
                    item["theme_id"]: item
                    for item in details
                }

                predicted_ids = {
                    item["theme_id"]
                    for item in details
                    if item["selected"]
                }

                current_ids = {
                    theme.id
                    for theme in (article.themes or [])
                }

                # 1. Старые связи, которые требуют проверки.
                for theme_id in current_ids - predicted_ids:
                    item = details_by_id[theme_id]

                    audit_rows.append({
                        "article_id": article.id,
                        "title": article.title,
                        "link": article.link,
                        "existing_theme": theme_by_id.get(
                            theme_id, theme_id
                        ),
                        "matched_title": "; ".join(
                            item["matched_title_keywords"]
                        ),
                        "matched_summary": "; ".join(
                            item["matched_summary_keywords"]
                        ),
                        "reason": item["reason"],
                        "summary_score": item["summary_score"],
                        "summary": article.summary or "",
                    })

                # 2. Новые предлагаемые связи.
                for theme_id in predicted_ids - current_ids:
                    item = details_by_id[theme_id]

                    suggestion_rows.append({
                        "article_id": article.id,
                        "title": article.title,
                        "link": article.link,
                        "suggested_theme": theme_by_id.get(
                            theme_id, theme_id
                        ),
                        "matched_title": "; ".join(
                            item["matched_title_keywords"]
                        ),
                        "matched_summary": "; ".join(
                            item["matched_summary_keywords"]
                        ),
                        "summary_score": item["summary_score"],
                        "summary": article.summary or "",
                    })

            processed += len(articles)
            offset += len(articles)

            print(f"Обработано статей: {processed}")

        # Сохраняем отчёт по старым назначениям.
        with open(
            "theme_audit.csv",
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "article_id",
                    "title",
                    "link",
                    "existing_theme",
                    "matched_title",
                    "matched_summary",
                    "reason",
                    "summary_score",
                    "summary",
                ],
            )

            writer.writeheader()
            writer.writerows(audit_rows)

        # Сохраняем отчёт по новым предложениям.
        with open(
            "theme_suggestions.csv",
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "article_id",
                    "title",
                    "link",
                    "suggested_theme",
                    "matched_title",
                    "matched_summary",
                    "summary_score",
                    "summary",
                ],
            )

            writer.writeheader()
            writer.writerows(suggestion_rows)

        print("\nАудит завершён.")
        print(f"Обработано статей: {processed}")
        print(f"Старых связей на проверку: {len(audit_rows)}")
        print(f"Новых предложений: {len(suggestion_rows)}")
        print("Создан theme_audit.csv")
        print("Создан theme_suggestions.csv")

    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
