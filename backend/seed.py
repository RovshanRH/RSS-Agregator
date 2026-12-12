import asyncio
from datetime import datetime, timezone, timedelta
from prisma import Prisma, types
from prisma.enums import Role
from passlib.context import CryptContext

# Инициализация контекста для хэширования паролей (должен совпадать с app/core/security.py)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

FEED_TITLES = {
    "https://feeds.bbci.co.uk/russian/rss.xml": "BBC Russian",
    "https://www.kommersant.ru/rss/daily.xml": "Коммерсантъ",
    "https://tass.ru/rss/v2.xml": "ТАСС",
    "https://ria.ru/export/rss2/archive/index.xml": "РИА Новости",
    "https://knife.media/feed/": "Knife.media",
    "https://journal.tinkoff.ru/feed/": "Тинькофф Журнал",
}


async def seed_external_feeds(db, feed_urls: list[str]) -> None:
    for url in feed_urls:
        title = FEED_TITLES[url]
        feed = await db.feed.upsert(
            where={"url": url},
            data={
                "create": {"url": url, "title": title},
                "update": {},
            },
        )
        print(f"✅ Создан/найден источник: {feed.title}")


async def main():
    db = Prisma()
    await db.connect()
    print("✅ Подключено к базе данных")

    try:
        # 1. Создаем тестовых пользователей
        users_data = [
            {"email": "anna@example.com", "password": "password"},
            {"email": "nastya@example.com", "password": "password"},
            {"email": "rovshan@example.com", "password": "password"},
            {
                "email": "admin@example.com",
                "password": "adminpassword",
                "name": "Test Administrator",
                "role": Role.admin,
            },
        ]

        created_users = []
        for u in users_data:
            # Проверяем, существует ли пользователь, чтобы не падать при повторном запуске
            existing = await db.user.find_unique(where={"email": u["email"]})
            if existing:
                if u.get("role") == Role.admin and existing.role != Role.admin:
                    existing = await db.user.update(
                        where={"id": existing.id},
                        data={"role": Role.admin},
                    )
                    print(f"✅ Пользователю {u['email']} назначена роль admin")
                else:
                    print(f"⚠️ Пользователь {u['email']} уже существует, пропускаем")
                created_users.append(existing)
            else:
                hashed_pw = pwd_context.hash(u["password"])
                user = await db.user.create(
                    data={
                        "email": u["email"],
                        "hashed_password": hashed_pw,
                        "name": u.get("name"),
                        "role": u.get("role", Role.user),
                    }
                )
                created_users.append(user)
                print(f"✅ Создан пользователь: {user.email}")

        # 2. Создаем тестовые темы
        themes_data = ["Технологии", "Наука", "Спорт"]
        created_themes = []
        for t_name in themes_data:
            theme = await db.theme.upsert(
                where={"name": t_name}, data={"create": {"name": t_name}, "update": {}}
            )
            created_themes.append(theme)
            print(f"✅ Создана/найдена тема: {theme.name}")

        # 3. Добавляем источники (Feed)
        feed_urls = [
            "https://feeds.bbci.co.uk/russian/rss.xml",
            "https://www.kommersant.ru/rss/daily.xml",
            "https://tass.ru/rss/v2.xml",
            "https://ria.ru/export/rss2/archive/index.xml",
            "https://knife.media/feed/",
            "https://journal.tinkoff.ru/feed/",
        ]
        await seed_external_feeds(db, feed_urls)

        test_feed_url = "https://example.com/test-rss"
        feed = await db.feed.upsert(
            where={"url": test_feed_url},
            data={
                "create": {
                    "url": test_feed_url,
                    "title": "Example Tech News",
                    "description": "Тестовая лента новостей",
                },
                "update": {},
            },
        )
        print(f"✅ Создан/найден источник: {feed.title}")

        # 4. Создаем тестовые статьи
        now = datetime.now(timezone.utc)
        articles_data: list[types.ArticleCreateWithoutRelationsInput] = [
            {
                "feed_id": feed.id,
                "title": "Прорыв в области искусственного интеллекта",
                "link": "https://example.com/ai-breakthrough",
                "summary": "Ученые представили новую модель, способную решать сложные задачи.",
                "published_at": now - timedelta(days=1),
            },
            {
                "feed_id": feed.id,
                "title": "Открытие новой экзопланеты",
                "link": "https://example.com/new-exoplanet",
                "summary": "Телескоп Джеймс Уэбб зафиксировал признаки воды в атмосфере.",
                "published_at": now - timedelta(days=2),
            },
            {
                "feed_id": feed.id,
                "title": "Финал чемпионата мира по футболу",
                "link": "https://example.com/football-final",
                "summary": "Невероятный матч завершился серией пенальти.",
                "published_at": now - timedelta(days=3),
            },
        ]

        await db.article.create_many(data=articles_data, skip_duplicates=True)
        print("✅ Созданы тестовые статьи")

        # 5. Связываем статьи с темами (Many-to-Many)
        articles = await db.article.find_many(order={"published_at": "desc"})
        if len(articles) >= 2:
            # Первая статья: Технологии + Наука
            await db.article.update(
                where={"id": articles[0].id},
                data={
                    "themes": {
                        "connect": [
                            {"id": created_themes[0].id},
                            {"id": created_themes[1].id},
                        ]
                    }
                },
            )
            # Вторая статья: Наука
            await db.article.update(
                where={"id": articles[1].id},
                data={"themes": {"connect": [{"id": created_themes[1].id}]}},
            )
            # Третья статья: Спорт
            await db.article.update(
                where={"id": articles[2].id},
                data={"themes": {"connect": [{"id": created_themes[2].id}]}},
            )
            print("✅ Статьи связаны с темами")

        # 6. Подписываем Анну на источник и тему "Технологии" для демонстрации агрегации
        anna = created_users[0]
        tech_theme = created_themes[0]

        await db.subscription.upsert(
            where={"user_id_feed_id": {"user_id": anna.id, "feed_id": feed.id}},
            data={"create": {"user_id": anna.id, "feed_id": feed.id}, "update": {}},
        )
        await db.themesubscription.upsert(
            where={"user_id_theme_id": {"user_id": anna.id, "theme_id": tech_theme.id}},
            data={
                "create": {"user_id": anna.id, "theme_id": tech_theme.id},
                "update": {},
            },
        )
        print(
            f"✅ Пользователь {anna.email} подписан на источник и тему '{tech_theme.name}'"
        )

        print("\n🎉 Заполнение базы данных успешно завершено!")

    except Exception as e:
        print(f"\n❌ Ошибка при заполнении базы данных: {e}")
        raise
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
