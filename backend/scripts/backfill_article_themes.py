
import asyncio

from prisma import Prisma

from app.services.theme_classifier import (
    classify_article_with_details,
)


BATCH_SIZE = 200

# None означает обработку всей базы.
MAX_ARTICLES = None

# True — только проверка.
# False — добавление новых связей.
DRY_RUN = True


async def main():
    db = Prisma()
    await db.connect()

    try:
        themes = await db.theme.find_many()

        if not themes:
            print("Темы не найдены. Классификация невозможна.")
            return

        offset = 0
        processed = 0

        links_to_add = 0
        links_not_confirmed = 0
        articles_with_new_links = 0

        while True:
            if MAX_ARTICLES is not None:
                remaining = MAX_ARTICLES - processed

                if remaining <= 0:
                    break

                batch_size = min(BATCH_SIZE, remaining)
            else:
                batch_size = BATCH_SIZE

            articles = await db.article.find_many(
                skip=offset,
                take=batch_size,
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

                # Темы, которые рекомендует классификатор.
                predicted_ids = {
                    item["theme_id"]
                    for item in details
                    if item["selected"]
                }

                # Темы, которые уже есть в базе.
                current_ids = {
                    theme.id
                    for theme in (article.themes or [])
                }

                # Новые связи, которые можно добавить.
                missing_ids = predicted_ids - current_ids

                # Существующие связи, которые не подтверждаются
                # текущим словарём. Это кандидаты на проверку,
                # а не автоматическое удаление.
                unconfirmed_ids = current_ids - predicted_ids

                if predicted_ids or current_ids:
                    print("\n" + "=" * 80)
                    print(f"Статья: {article.title}")

                    for item in details:
                        theme_id = item["theme_id"]

                        # Выводим только найденные темы
                        # и уже назначенные статье темы.
                        if (
                            not item["selected"]
                            and theme_id not in current_ids
                        ):
                            continue

                        status = (
                            "ОПРЕДЕЛЕНА"
                            if item["selected"]
                            else "НЕ ПОДТВЕРЖДЕНА СЛОВАРЁМ"
                        )

                        print(
                            f"\nТема: {item['theme_name']}"
                        )
                        print(f"Статус: {status}")

                        print(
                            "Совпадения в заголовке:",
                            item["matched_title_keywords"] or "нет",
                        )

                        print(
                            "Совпадения в описании:",
                            item["matched_summary_keywords"] or "нет",
                        )

                        print(
                            "Баллы описания:",
                            item["summary_score"],
                        )

                        print("Причина:", item["reason"])

                    current_names = [
                        theme.name
                        for theme in (article.themes or [])
                    ]

                    predicted_names = [
                        item["theme_name"]
                        for item in details
                        if item["selected"]
                    ]

                    print("\nУже назначенные темы:", current_names)
                    print("Новые предсказания:", predicted_names)

                if missing_ids:
                    articles_with_new_links += 1
                    links_to_add += len(missing_ids)

                    if not DRY_RUN:
                        await db.article.update(
                            where={"id": article.id},
                            data={
                                "themes": {
                                    "connect": [
                                        {"id": theme_id}
                                        for theme_id in sorted(missing_ids)
                                    ]
                                }
                            },
                        )

                links_not_confirmed += len(unconfirmed_ids)

            processed += len(articles)
            offset += len(articles)

            print("\n" + "-" * 60)
            print(f"Обработано статей: {processed}")
            print(f"Кандидатов на добавление связей: {links_to_add}")
            print(
                "Существующих связей, требующих проверки:",
                links_not_confirmed,
            )

        print("\n" + "=" * 60)
        print("КЛАССИФИКАЦИЯ ЗАВЕРШЕНА")
        print("=" * 60)

        print(f"Обработано статей: {processed}")
        print(f"Статей с новыми связями: {articles_with_new_links}")

        if DRY_RUN:
            print(f"Потенциальных новых связей: {links_to_add}")
        else:
            print(f"Добавлено новых связей: {links_to_add}")

        print(
            "Существующих связей, требующих проверки:",
            links_not_confirmed,
        )

        print(f"Режим проверки: {DRY_RUN}")

        print(
            "\nВажно: существующие неподтверждённые связи "
            "автоматически не удалялись."
        )

    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
