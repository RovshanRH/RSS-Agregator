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
- Умная агрегация: подписки на источники и темы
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
DATABASE_URL="postgresql://postgres:<ваш пароль>@localhost:5432/rss_aggregator?schema=public"
SECRET_KEY="сгенерируйте через: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7
REDIS_URL="redis://localhost:6379"
CACHE_TTL_SECONDS=60
USER_AGENT="MyRSSAggregator/1.0 (+https://my-domain.com/bot-policy)"
```

### 5. Запуск backend, PostgreSQL, Redis и worker через Docker Compose

```bash
# Выполните команды из папки backend
Copy-Item .env.example .env
# Укажите в .env настоящий SECRET_KEY (не оставляйте текст-подсказку из примера)
docker compose up --build -d
```

Compose запускает отдельные сервисы `backend`, `db` (PostgreSQL), `redis` и `worker`.
Пароль `POSTGRES_PASSWORD=postgres` из примера предназначен только для локальной разработки.
Для контейнеров `DATABASE_URL` и `REDIS_URL` автоматически используют DNS-имена `db` и `redis`;
для локального запуска Python-приложения оставьте в `.env` адреса `localhost`.
Ротационные логи API, worker и действий пользователей сохраняются непосредственно в
`backend/logs/` на компьютере (файлы `backend.log`, `worker.log` и `user_actions.log`).

### Кэш Redis и оптимизация БД

Redis кэширует публичные списки и карточки статей, источники и темы. Время жизни
задается `CACHE_TTL_SECONDS` (по умолчанию 60 секунд); успешные изменения статей,
источников, тем и импорт RSS инвалидируют связанные записи. Персональные данные
пользователей в кэш не попадают. Если Redis временно недоступен, API журналирует
ошибку и продолжает читать данные из PostgreSQL.

Запросы списка и общего количества выполняются параллельно, а статьи из RSS сохраняются
одной пакетной операцией вместо запроса на каждую запись. Для сортировки статей по дате
добавлен индекс `Article.published_at`; после обновления схемы примените `prisma db push`.

Проверьте состояние сервисов:

```bash
docker compose ps
```

### 6. Инициализация базы данных

Синхронизируйте схему после первого запуска или изменения Prisma-моделей:

```bash
docker compose exec backend prisma db push
```

Python-клиент Prisma генерируется при сборке Docker-образа.

### 7. Заполнение тестовыми данными (опционально)

```bash
docker compose exec backend python seed.py
```

Это создаст:
- 4 тестовых пользователя: `anna@example.com`, `nastya@example.com`, `rovshan@example.com` (пароль: `password`), `admin@example.com` (администратор, пароль: `adminpassword`)
- 3 темы: Технологии, Наука, Спорт
- 1 тестовый источник с 3 статьями
- Подписки для пользователя Anna

### 8. Запуск API-сервера

В Docker Compose API уже запущен:

```text
http://localhost:8000
```

Для локального запуска без Docker:

```bash
uvicorn app.main:app --reload --port 8000
```

### 9. Запуск воркера фоновых задач (в отдельном терминале)

При запуске через Docker Compose worker запускается автоматически. Для локального запуска:

```bash
# Не забудьте активировать venv
arq app.tasks.worker.WorkerSettings
```

Воркер будет:
- Каждые 15 минут обновлять RSS-ленты
- Каждую ночь в 3:00 удалять истёкшие refresh-токены

### Логирование

HTTP-журнал содержит пользователя (ID, если запрос авторизован, иначе IP клиента), метод,
путь без query-параметров, статус и время обработки. Каждый запрос получает `X-Request-ID`;
валидный входящий заголовок сохраняется, а при его отсутствии или некорректном значении
создаётся новый UUID. ID попадает в ответ и в связанные с запросом сообщения журнала.
Парсер отдельно регистрирует ошибки получения/разбора RSS и сохранения результатов в БД.
Ошибки Prisma и проверки соединения worker с Redis также логируются вместе с traceback.

#### Логирование действий пользователя
При открытии отдельной статьи авторизованным пользователем журналирует событие чтения
с ID пользователя, ID статьи и hostname источника. Анонимные просмотры не связываются с
пользователями; полный URL, query-параметры, email и содержимое статьи в это событие не входят.

По умолчанию файлы находятся в `backend/logs/` при локальном запуске и в той же папке
при запуске через Docker Compose. Compose монтирует её в контейнеры, поэтому новые записи
видны на хосте сразу. События чтения авторизованными пользователями направляются только
в `user_actions.log`; остальные backend-события записываются в `backend.log`.
Настройки в `.env`:
`LOG_LEVEL`, `LOG_DIR`, `LOG_FILE`, `LOG_MAX_BYTES` (10 MiB) и `LOG_BACKUP_COUNT` (5).
Просмотреть вывод контейнеров также можно командой `docker compose logs -f backend worker`.

### Тесты

Установите инструменты разработки и запустите модульные тесты из папки `backend`:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Тесты API используют ASGI-клиент и подменяют обращения к БД; тесты парсера используют
мок HTTP-транспорта, поэтому тестовый прогон не требует запущенных PostgreSQL, Redis
или внешних RSS-сайтов.

GitHub Actions запускает те же проверки для каждого push и pull request в
`.github/workflows/ci.yml`, включая Ruff для всех Python-файлов backend.

Документация Swagger UI будет доступна по адресу: **http://localhost:8000/docs**

## API Endpoints

Backend API follows `Mews-News_API_Документация 1.3` and is also available in Swagger at `/docs`.

| Метод | Путь | Доступ |
|-------|------|--------|
| POST | `/api/auth/register`, `/api/auth/login` | Гость |
| DELETE | `/api/auth/logout` | Авторизованный пользователь |
| GET, PATCH, DELETE | `/api/users/me` | Авторизованный пользователь |
| GET, POST | `/api/sources` | Просмотр — всем; создание — администратору |
| GET, PATCH, DELETE | `/api/sources/{id}` | Просмотр — всем; изменение/удаление — администратору |
| GET | `/api/sources/{id}/stats` | Всем |
| GET, POST | `/api/articles` | Просмотр — всем; создание — администратору |
| GET, PATCH, DELETE | `/api/articles/{id}` | Просмотр — всем; изменение/удаление — администратору |
| GET, POST | `/api/themes` | Просмотр — всем; создание — администратору |
| GET, PATCH, DELETE | `/api/themes/{id}` | Просмотр — всем; изменение/удаление — администратору |
| GET, POST | `/api/favorites` | Авторизованный пользователь |
| DELETE | `/api/favorites/{article_id}` | Авторизованный пользователь |
| GET | `/api/favorites/viewed` | Авторизованный пользователь |
| GET, POST, DELETE | `/api/users/me/sources`, `/api/users/me/sources/{id}` | Авторизованный пользователь |
| GET, POST, DELETE | `/api/users/me/themes`, `/api/users/me/themes/{id}` | Авторизованный пользователь |
| GET | `/api/users/me/articles` | Авторизованный пользователь |
| GET | `/api/system/rss/refresh` | Администратор |
| GET | `/api/health` | Всем |
| GET, PATCH | `/api/notifications/me`, `/api/notifications/me/{id}/read` | Авторизованный пользователь |
| PATCH | `/api/notifications/me/read-all` | Авторизованный пользователь |
| GET, POST | `/api/auth/forgot-password`, `/api/auth/reset-password` | Гость |
| POST | `/api/auth/verify-email`, `/api/auth/resend-verification` | Гость |
| POST | `/api/auth/change-password` | Авторизованный пользователь |

Коллекции принимают `page` и `limit` (по умолчанию 1 и 20). Для источников доступен `q`; для статей и избранного — `source_id`, `theme_id`, `sort`, `q`, `from`, `to`. Допустимые значения `sort`: `datetime_asc`, `datetime_desc`, `theme`, `source`.

Роль задается enum `Role` в поле `User.role` (`Role.user`/`Role.admin`); новые аккаунты получают `Role.user`. Для подтверждения почты и сброса пароля настройте `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM` и `APP_BASE_URL`. Если SMTP не настроен, эти операции возвращают `503`, а не создают недоставляемые токены. Обновите структуру БД после изменения Prisma-модели командой `prisma db push`, затем выполните `prisma generate`.

`seed.py` создает тестового администратора `admin@example.com`. Для назначения роли другому аккаунту используйте Prisma Studio или SQL, например: `UPDATE "User" SET role = 'admin' WHERE email = 'admin@example.com';`. `/api/auth/logout` отзывает все сохраненные refresh-токены текущего пользователя, так как endpoint документации не передает идентификатор отдельной сессии.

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

| Email | Пароль | Роль / подписки |
|-------|--------|------------------|
| anna@example.com | password | Пользователь; источник "Example Tech News", тема "Технологии" |
| nastya@example.com | password | Пользователь |
| rovshan@example.com | password | Пользователь |
| admin@example.com | adminpassword | Администратор |
