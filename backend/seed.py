import asyncio
from datetime import datetime, timezone, timedelta
from prisma import Prisma, types
from prisma.enums import Role
from passlib.context import CryptContext

# Инициализация контекста для хэширования паролей (должен совпадать с app/core/security.py)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

FEED_TITLES = {
    "https://www.kommersant.ru/rss/main.xml": "Коммерсантъ",
    "https://tass.ru/rss/v2.xml": "ТАСС",
    "https://kp.ru/rss/allsections.xml": "Комсомольская правда",
    "https://knife.media/feed/": "Нож",
    "http://banki.ru/xml/news.rss": "Банки.ру",
    "https://nplus1.ru/rss": "N+1",
    "https://www.interfax.ru/rss.asp": "Интерфакс",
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
        themes_data = {
            "Технологии": [
                "искусственный интеллект",
                "нейросеть",
                "машинное обучение",
                "робототехника",
                "робот",
                "процессор",
                "кибербезопасность",
                "информационная безопасность",
                "программное обеспечение",
                "смартфон",
                "беспилотник",
                "дрон",
                "микросхема",
                "сканер",
                "сотовая связь",
                "мобильная связь",
                "телекоммуникация",
            ],
            "Наука": [
                "экзопланета",
                "астрономия",
                "космос",
                "галактика",
                "физика",
                "биология",
                "химия",
                "эксперимент",
                "научное открытие",
                "научное исследование",
                "учёный",
                "исследователь",
                "лаборатория",
                "телескоп",
                "новый вид",
                "млекопитающее",
            ],
            "Спорт": [
                "футбол",
                "хоккей",
                "баскетбол",
                "теннис",
                "чемпионат",
                "турнир",
                "матч",
                "спортсмен",
                "тренер",
                "фигурист",
                "бокс",
                "боксёр",
                "боец",
                "соревнование",
                "сборная",
                "олимпийский комитет",
                "тяжёлая атлетика",
                "лёгкая атлетика",
                "хоккеист",
                "футболист",
                "баскетболист",
                "теннисист",
                "фигурное катание",
                "кубок",
                "олимпиада",
                "спортивная федерация",
                "спортивный турнир",
                "спортивный чемпионат",
            ],
            "Политика": [
                "правительство",
                "госдума",
                "государственная дума",
                "парламент",
                "законопроект",
                "выборы",
                "государственная политика",
                "министерство",
                "министр",
                "депутат",
                "мид",
                "министр иностранных дел",
                "дипломат",
                "дипломатия",
                "международные отношения",
                "международные переговоры",
                "мирные переговоры",
                "саммит",
                "посольство",
                "посол",
                "санкции",
                "президентские выборы",
                "администрация президента",
                "глава государства",
                "межправительственная комиссия",
                "переговоры",
                "перемирие",
                "внешняя политика",
                "дипломатические отношения",
                "глава мид",
                "министр иностранных дел",
                "военный конфликт",
                "международный конфликт",
                "политический кризис",
                "международный саммит",
                "мирное соглашение",
                "военно-политический",
                "государственная граница",
                "урегулирование конфликта",
            ],
            "Экономика": [
                "инфляция",
                "ключевая ставка",
                "процентная ставка",
                "центробанк",
                "банк россии",
                "цб",
                "ввп",
                "бюджет",
                "рубль",
                "налог",
                "налогообложение",
                "экономический рост",
                "экономика",
                "нефть",
                "газ",
                "добыча нефти",
                "добыча газа",
                "экспорт",
                "импорт",
                "товарооборот",
                "доход",
                "выручка",
                "прибыль",
                "инвестиция",
                "субсидия",
                "кредит",
                "ипотека",
                "промышленность",
                "финансы",
                "экономическое сотрудничество",
                "рынок жилья",
                "недвижимость",
                "аренда жилья",
                "аренда",
                "новостройка",
                "застройщик",
                "курс валют",
                "валюта",
                "доллар",
                "евро",
                "обменный курс",
                "вклад",
                "банковский вклад",
                "депозит",
                "кредитная карта",
                "заём",
                "микрофинансовая организация",
                "кэшбэк",
                "накопления",
                "сбережения",
                "ставка по вкладу",
                "тариф",
                "банковский сектор",
                "внешнеторговые расчёты",
            ],
            "Общество": [
                "образование",
                "социальная политика",
                "население",
                "безработица",
                "социальная защита",
                "общественный транспорт",
                "школа",
                "университет",
                "вуз",
                "детский сад",
                "многодетная семья",
                "пенсия",
                "пенсионер",
                "пособие",
                "социальная поддержка",
                "социальный фонд",
                "трудоустройство",
                "занятость населения",
                "реабилитация детей",
                "дети-инвалиды",
                "социальная выплата",
                "льгота",
                "пособие",
                "демография",
                "рождаемость",
                "коммунальные услуги",
                "жилищно-коммунальные услуги",
                "пенсионер",
                "пожилые люди",
                "трудоустройство",
                "вакансия",
                "социальная программа",
                "многодетные семьи",
            ],
            "Медицина": [
                "здравоохранение",
                "вакцина",
                "вакцинация",
                "лечение",
                "диагностика",
                "медицинское исследование",
                "заболевание",
                "врач",
                "больница",
                "пациент",
                "лекарство",
                "медицинская помощь",
                "хирургическое вмешательство",
                "хирургическая операция",
                "пластическая хирургия",
                "медицинский препарат",
                "лекарственный препарат",
                "химиотерапия",
                "опухоль",
                "диабет",
                "инфекция",
                "эпидемия",
                "реабилитация",
                "симптом",
                "грипп",
                "отравление",
            ],
            "Культура": [
                "кино",
                "кинематограф",
                "театр",
                "фильм",
                "кинофильм",
                "кинопрокат",
                "кинематограф",
                "телесериал",
                "шоу-бизнес",
                "певец",
                "певица",
                "актёр",
                "актриса",
                "кинопремьера",
                "премьера фильма",
                "кассовые сборы",
                "литературное произведение",
                "музыкальный альбом",
                "телеведущий",
                "литература",
                "музей",
                "выставка",
                "фестиваль",
                "актёр",
                "режиссёр",
                "писатель",
                "книга",
                "концерт",
                "музыка",
                "премьера",
                "спектакль",
                "сериал",
            ],
            "Экология": [
                "климат",
                "экосистема",
                "загрязнение",
                "биоразнообразие",
                "окружающая среда",
                "изменение климата",
                "выброс",
                "переработка отходов",
                "утилизация отходов",
                "заповедник",
                "лесной пожар",
                "защита природы",
                "экологический ущерб",
                "экологическая катастрофа",
                "природоохранная деятельность",
            ],
        }
        created_themes = {}

        for t_name, keywords in themes_data.items():
            theme = await db.theme.upsert(
                where={"name": t_name},
                data={
                    "create": {
                        "name": t_name,
                        "keywords": keywords,
                    },
                    "update": {
                        "keywords": keywords,
                    },
                },
            )

            created_themes[t_name] = theme

            print(f" Создана/обновлена тема: {theme.name}")

        # 3. Добавляем источники (Feed)
        feed_urls = list(FEED_TITLES.keys())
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

        # 5. Связываем только конкретные тестовые статьи с темами.

        test_article_themes = {
            "https://example.com/ai-breakthrough": [
                "Технологии",
                "Наука",
            ],
            "https://example.com/new-exoplanet": [
                "Наука",
            ],
            "https://example.com/football-final": [
                "Спорт",
            ],
        }

        test_articles = await db.article.find_many(
            where={
                "link": {
                    "in": list(test_article_themes.keys()),
                }
            }
        )

        for article in test_articles:
            theme_names = test_article_themes.get(article.link, [])

            theme_ids = [
                created_themes[name].id
                for name in theme_names
            ]

            if not theme_ids:
                continue

            await db.article.update(
                where={"id": article.id},
                data={
                    "themes": {
                        "connect": [
                            {"id": theme_id}
                            for theme_id in theme_ids
                        ]
                    }
                },
            )

        print(" Тестовые статьи связаны с темами")

        # 6. Подписываем Анну на источник и тему "Технологии" для демонстрации агрегации
        anna = created_users[0]
        tech_theme = created_themes["Технологии"]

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
