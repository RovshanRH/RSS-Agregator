
import asyncio
import sys
from pathlib import Path

from prisma import Prisma

from app.services.theme_classifier import (
    classify_article_with_details,
)

# Добавляем backend в пути поиска Python.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# Размер одной партии статей.
BATCH_SIZE = 200

# None — обработать всю базу.
MAX_ARTICLES = None

# True — только проверка, без изменений в БД.
# False — сохранить новые тематические связи.
DRY_RUN = False

# Показывать подробности классификации.
# True — подробный вывод для статей с изменениями или сомнениями.
# False — только итоговую статистику.
VERBOSE = True


async def main():
    db = Prisma()
    await db.connect()

    try:
        # --------------------------------------------------
        # 1. Получаем список тем.
        # --------------------------------------------------

        themes = await db.theme.find_many()

        if not themes:
            print("Темы не найдены. Классификация невозможна.")
            return

        print("=" * 70)
        print("ПЕРЕПРОВЕРКА ТЕМАТИЧЕСКИХ СВЯЗЕЙ СТАТЕЙ")
        print("=" * 70)

        print(f"Найдено тем: {len(themes)}")
        print(f"Размер партии: {BATCH_SIZE}")
        print(f"Максимум статей: {MAX_ARTICLES}")
        print(f"Режим проверки: {DRY_RUN}")

        # --------------------------------------------------
        # 2. Счётчики.
        # --------------------------------------------------

        offset = 0
        processed = 0

        links_to_add = 0
        links_added = 0
        links_not_confirmed = 0

        articles_with_new_links = 0
        articles_with_unconfirmed_links = 0

        # --------------------------------------------------
        # 3. Обрабатываем статьи партиями.
        # --------------------------------------------------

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
                order={
                    "id": "asc",
                },
                include={
                    "themes": True,
                },
            )

            if not articles:
                break

            print(
                f"\nОбработка партии: "
                f"{processed + 1}–{processed + len(articles)}"
            )

            # --------------------------------------------------
            # 4. Классифицируем каждую статью.
            # --------------------------------------------------

            for article in articles:

                details = classify_article_with_details(
                    title=article.title,
                    summary=article.summary,
                    themes=themes,
                )

                # Темы, которые определил классификатор.
                predicted_ids = {
                    item["theme_id"]
                    for item in details
                    if item["selected"]
                }

                # Темы, которые уже назначены статье.
                current_ids = {
                    theme.id
                    for theme in (article.themes or [])
                }

                # Новые связи.
                missing_ids = predicted_ids - current_ids

                # Существующие связи, которые классификатор
                # сейчас не подтверждает.
                # Это не означает, что их нужно удалять.
                unconfirmed_ids = current_ids - predicted_ids

                if missing_ids:
                    articles_with_new_links += 1
                    links_to_add += len(missing_ids)

                if unconfirmed_ids:
                    articles_with_unconfirmed_links += 1
                    links_not_confirmed += len(unconfirmed_ids)

                # --------------------------------------------------
                # 5. Подробная диагностика.
                # --------------------------------------------------

                if VERBOSE and (missing_ids or unconfirmed_ids):

                    print("\n" + "-" * 70)
                    print(f"Статья: {article.title}")
                    print(f"ID: {article.id}")

                    current_names = [
                        theme.name
                        for theme in (article.themes or [])
                    ]

                    predicted_names = [
                        item["theme_name"]
                        for item in details
                        if item["selected"]
                    ]

                    print(
                        "\nУже назначенные темы:",
                        current_names,
                    )

                    print(
                        "Темы, определённые классификатором:",
                        predicted_names,
                    )

                    if missing_ids:
                        print("\nНовые связи для добавления:")

                        for item in details:
                            if item["theme_id"] in missing_ids:
                                print(
                                    f"  + {item['theme_name']}"
                                    f" | Причина: {item['reason']}"
                                )

                    if unconfirmed_ids:
                        print("\nСуществующие связи для проверки:")

                        for theme in (article.themes or []):
                            if theme.id in unconfirmed_ids:
                                print(
                                    f"  ? {theme.name}"
                                    " | Классификатор сейчас не подтвердил"
                                )

                # --------------------------------------------------
                # 6. Сохраняем только новые связи.
                # --------------------------------------------------

                if missing_ids and not DRY_RUN:

                    await db.article.update(
                        where={
                            "id": article.id,
                        },
                        data={
                            "themes": {
                                "connect": [
                                    {"id": theme_id}
                                    for theme_id in sorted(missing_ids)
                                ]
                            }
                        },
                    )

                    links_added += len(missing_ids)

            # --------------------------------------------------
            # 7. Статистика после каждой партии.
            # --------------------------------------------------

            processed += len(articles)
            offset += len(articles)

            print("\n" + "-" * 70)
            print(f"Обработано статей: {processed}")
            print(f"Статей с новыми связями: {articles_with_new_links}")
            print(f"Потенциальных новых связей: {links_to_add}")
            print(
                "Существующих связей, требующих проверки:",
                links_not_confirmed,
            )

            if not DRY_RUN:
                print(f"Фактически добавлено связей: {links_added}")

        # --------------------------------------------------
        # 8. Итоговая статистика.
        # --------------------------------------------------

        print("\n" + "=" * 70)
        print("КЛАССИФИКАЦИЯ ЗАВЕРШЕНА")
        print("=" * 70)

        print(f"Обработано статей: {processed}")

        print(
            f"Статей с новыми связями: "
            f"{articles_with_new_links}"
        )

        print(f"Потенциальных новых связей: {links_to_add}")

        if DRY_RUN:
            print(
                "Фактически добавлено связей: 0 "
                "(включён режим проверки)"
            )
        else:
            print(f"Фактически добавлено связей: {links_added}")

        print(
            "Статей с неподтверждёнными существующими связями:",
            articles_with_unconfirmed_links,
        )

        print(
            "Существующих связей, требующих проверки:",
            links_not_confirmed,
        )

        print(f"Режим проверки: {DRY_RUN}")

        print("\nВАЖНО:")
        print(
            "Существующие тематические связи автоматически "
            "не удалялись."
        )

        if DRY_RUN:
            print(
                "Для сохранения новых связей после проверки "
                "нужно установить DRY_RUN = False."
            )

    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
