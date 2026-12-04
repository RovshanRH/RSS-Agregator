# RSS Aggregator Backend

Бэкенд для агрегатора RSS-новостей с персональной лентой, системой подписок на источники и темы, а также функционалом избранного.

## Возможности

### Пользователи и аутентификация
- Регистрация и вход по email/паролю
- OAuth2-аутентификация с JWT (access + refresh токены)
- Управление сессиями: выход с текущего устройства или со всех устройств
- Просмотр активных сессий с информацией об устройстве и IP

### RSS-ленты
- Добавление новых источников по URL
- Автоматический парсинг RSS/Atom лент
- Периодическое обновление лент через фоновые задачи (ARQ + Redis)

### Темы и подписки
- Создание тем для категоризации статей
- Подписка на источники (Feed) и темы (Theme)
- Связь статей с темами (многие-ко-многим)

### Персональная лента
- Умная агрегация: статьи из подписанных источников + статьи с подписанными темами
- Пагинация с курсорной навигацией
- Флаг `is_favorite` для отображения статуса избранного

### Избранное
- Добавление статей в избранное
- Удаление из избранного
- Просмотр списка избранного с сортировкой по дате добавления

## 🛠 Стек технологий

| Компонент | Технология |
|-----------|------------|
| Web-фреймворк | FastAPI |
| ORM | Prisma (prisma-client-py) |
| База данных | PostgreSQL 17 |
| Очередь задач | ARQ (на базе Redis) |
| Аутентификация | JWT (python-jose) + bcrypt |
| HTTP-клиент | httpx (асинхронный) |
| Парсинг RSS | feedparser |

## Структура проекта

```
rss_aggregator/
├── app/
│   ├── api/                  # Роутеры (эндпоинты)
│   │   ├── deps.py           # Зависимости FastAPI
│   │   ├── feeds.py          # Управление RSS-лентами
│   │   ├── articles.py       # Работа со статьями
│   │   ├── users.py          # Аутентификация и пользователи
│   │   ├── themes.py         # Темы и подписки на них
│   │   └── favorites.py      # Избранное
│   ├── core/
│   │   ├── config.py         # Настройки (Pydantic Settings)
│   │   └── security.py       # JWT, хэширование паролей
│   ├── schemas/              # Pydantic-модели (DTO)
│   │   ├── user.py
│   │   ├── auth.py
│   │   ├── feed.py
│   │   ├── theme.py
│   │   ├── article.py
│   │   └── favorite.py
│   ├── services/             # Бизнес-логика
│   │   └── rss_parser.py     # Парсинг RSS-лент
│   ├── tasks/
│   │   └── worker.py         # Фоновые задачи (ARQ)
│   ├── db.py                 # Клиент Prisma
│   └── main.py               # Точка входа FastAPI
├── prisma/
│   └── schema.prisma         # Схема базы данных
├── tests/                    # Тесты (pytest)
├── .env                      # Переменные окружения
├── requirements.txt          # Зависимости Python
├── seed.py                   # Скрипт заполнения БД
└── docker-compose.yml        # PostgreSQL + Redis
```

## Требования

- **Python** 3.11+
- **Node.js** LTS (нужен для `prisma generate`)
- **Docker** и **Docker Compose** (для PostgreSQL и Redis)

## Установка и запуск

### 1. Клонирование и подготовка

```bash
git clone <your-repo-url>
cd rss_aggregator
```

### 2. Создание виртуального окружения

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows (cmd)
.venv\Scripts\activate

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
```

### 3. Установка зависимостей

```bash
pip install -U pip
pip install -r requirements.txt
```

### 4. Настройка переменных окружения

Создайте файл `.env` в корне проекта:

```env
DATABASE_URL="postgresql://postgres:postgres@localhost:5432/rss_aggregator?schema=public"
SECRET_KEY="сгенерируйте через: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7
REDIS_URL="redis://localhost:6379"
USER_AGENT="MyRSSAggregator/1.0 (+https://my-domain.com/bot-policy)"
```

### 5. Запуск PostgreSQL и Redis через Docker

```bash
docker compose up -d db redis
```

Проверьте, что сервисы поднялись:

```bash
docker compose ps
```

### 6. Инициализация базы данных

```bash
# Применяем схему Prisma к БД
prisma db push

# Генерируем Python-клиент
prisma generate
```

### 7. Заполнение тестовыми данными (опционально)

```bash
python seed.py
```

Это создаст:
- 3 тестовых пользователя: `anna@example.com`, `nastya@example.com`, `rovshan@example.com` (пароль: `password`)
- 3 темы: Технологии, Наука, Спорт
- 1 тестовый источник с 3 статьями
- Подписки для пользователя Anna

### 8. Запуск API-сервера

```bash
uvicorn app.main:app --reload --port 8000
```

Документация Swagger UI будет доступна по адресу: **http://localhost:8000/docs**

### 9. Запуск воркера фоновых задач (в отдельном терминале)

```bash
# Не забудьте активировать venv
arq app.tasks.worker.WorkerSettings
```

Воркер будет:
- Каждые 15 минут обновлять RSS-ленты
- Каждую ночь в 3:00 удалять истёкшие refresh-токены

## API Endpoints

### Аутентификация

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/api/users/register` | Регистрация нового пользователя |
| POST | `/api/users/login` | Вход, получение access + refresh токенов |
| POST | `/api/users/refresh` | Обновление access-токена через refresh |
| POST | `/api/users/logout` | Выход с текущего устройства |
| POST | `/api/users/logout-all` | Выход со всех устройств |
| GET | `/api/users/me` | Информация о текущем пользователе |

### RSS-ленты

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/api/feeds/` | Добавить новую RSS-ленту |
| GET | `/api/feeds/` | Список всех лент |

### Темы

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/api/themes/` | Список всех тем |
| POST | `/api/themes/` | Создать новую тему |
| GET | `/api/themes/my` | Темы, на которые подписан пользователь |
| POST | `/api/themes/{id}/subscribe` | Подписаться на тему |
| DELETE | `/api/themes/{id}/subscribe` | Отписаться от темы |

### Статьи

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/api/articles/my-feed` | Персональная агрегированная лента |

### Избранное

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/api/favorites/` | Список избранных статей |
| POST | `/api/favorites/{article_id}` | Добавить статью в избранное |
| DELETE | `/api/favorites/{article_id}` | Удалить из избранного |

## Примеры запросов

### Регистрация

```bash
curl -X POST http://localhost:8000/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "password123"}'
```

### Логин

```bash
curl -X POST http://localhost:8000/api/users/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=anna@example.com&password=password"
```

Ответ:
```json
{
  "access_token": "eyJhbGc...",
  "refresh_token": "eyJhbGc...",
  "token_type": "bearer"
}
```

### Получение персональной ленты

```bash
curl -X GET "http://localhost:8000/api/articles/my-feed?page=1&size=20" \
  -H "Authorization: Bearer <your_access_token>"
```

### Добавление статьи в избранное

```bash
curl -X POST http://localhost:8000/api/favorites/<article_id> \
  -H "Authorization: Bearer <your_access_token>"
```

## Полезные команды Prisma

```bash
# Открыть GUI для просмотра данных
prisma studio

# Сформатировать схему
prisma format

# Валидировать схему
prisma validate

# Создать миграцию (для продакшена)
prisma migrate dev --name <migration_name>

# Применить миграции в продакшене
prisma migrate deploy

# Сбросить базу данных (осторожно!)
prisma migrate reset
```

## Тестовые пользователи (после seed.py)

| Email | Пароль | Подписки |
|-------|--------|----------|
| anna@example.com | password | Источник "Example Tech News", тема "Технологии" |
| nastya@example.com | password | — |
| rovshan@example.com | password | — |
