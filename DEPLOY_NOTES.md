# Интеграция фронтенда с обновлённым backend и автодеплой

В архиве находится patch-набор файлов, которые нужно добавить или заменить в корне репозитория RSS-Agregator.

## Что исправлено во frontend

- Авторизация переведена на `/api/auth/login`, `/api/auth/register`, `/api/auth/refresh` и `DELETE /api/auth/logout`; вход отправляет JSON, а не form-data.
- Каталог источников читается из `/api/sources`; личные подписки, подписка и отписка используют `/api/users/me/sources`.
- Каталог тем читается из `/api/themes`; личные подписки используют `/api/users/me/themes`.
- Учитывается, что создание новых источников и тем ограничено ролью `admin`.
- Избранное обрабатывается как пагинированный ответ `{data, page, limit, total}`; поле источника называется `source_title`.
- Профиль получает данные `/api/users/me`, а счётчики активности вычисляет по `total` личных источников, тем и избранных статей.
- Лента без поиска использует `/api/articles/my-feed`. Для поиска используются два доступных backend-фильтра `sources` и `themes`, затем их результаты объединяются на клиенте. При таком поиске загружается до 100 совпадений на каждый фильтр, потому что агрегирующий `/api/articles/my-feed` пока не принимает параметр `q`.
- В локальной разработке Vite проксирует `/api` на `http://127.0.0.1:8000`; в Docker это делает Nginx.

## Установка patch-набора

Распакуйте архив в корень репозитория с сохранением структуры каталогов и согласитесь на замену перечисленных файлов. В частности, `backend/docker-compose.yml` расширен сервисом `frontend`.

## GitHub Actions

Файл `.github/workflows/deploy.yml` запускает:

1. Backend-тесты из `backend/tests`.
2. ESLint и production build фронтенда.
3. Docker Compose integration smoke test: поднимает PostgreSQL, Redis, FastAPI и Nginx, создаёт схему в одноразовой CI-базе через `prisma db push`, затем проверяет регистрацию, вход, защищённый профиль, списки подписок, избранное и персональную ленту через Nginx.
4. При push в `main` — обновляет VPS по SSH и выполняет `docker compose up -d --build`.

Добавьте в GitHub → Settings → Secrets and variables → Actions следующие secrets:

- `DEPLOY_HOST` — IP-адрес или домен VPS.
- `DEPLOY_USER` — SSH-пользователь.
- `DEPLOY_SSH_KEY` — приватный SSH-ключ для входа на VPS.
- `DEPLOY_PATH` — абсолютный путь к клону репозитория на VPS, например `/opt/rss-aggregator`.

На VPS заранее должны быть установлены Docker Engine и Docker Compose, репозиторий должен быть клонирован в `DEPLOY_PATH`, а у сервера должен быть доступ к `origin` для `git fetch` (для приватного репозитория настройте deploy key). Создайте `backend/.env` с production-переменными, включая сильный `SECRET_KEY` и параметры PostgreSQL. Этот файл не должен попадать в Git.

Порт сайта по умолчанию — `80`; его можно изменить переменной `FRONTEND_PORT` в `backend/.env`. Backend API проксируется через Nginx по пути `/api`.

Важно: `prisma db push` используется только в одноразовой CI-базе для интеграционного smoke test. На production workflow не применяет миграции автоматически. Перед первым production запуском отдельно проверьте историю миграций и примените нужные миграции к базе данных согласно README backend. Не выполняйте `prisma db push` вслепую на существующей production-базе.

## Проверки вручную

Из корня репозитория:

```bash
cd frontend
npm install
npm run lint
npm run build

cd ../backend
pip install -r requirements.txt -r requirements-dev.txt
prisma generate
pytest -q
```

Для локальной разработки frontend `.env` можно оставить с `VITE_API_URL=` (пустое значение). Vite proxy направит запросы `/api` на FastAPI `127.0.0.1:8000`.
