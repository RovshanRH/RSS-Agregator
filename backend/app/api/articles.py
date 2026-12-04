from fastapi import APIRouter, Depends
from prisma import Prisma
from app.api.deps import get_current_user, PaginationParams
from app.db import db

router = APIRouter()

@router.get("/my-feed")
async def get_my_aggregated_feed(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends()
):
    """
    Получает персональную ленту новостей:
    статьи из подписанных источников ИЛИ статьи с подписанными темами.
    """
    # 1. Получаем ID источников, на которые подписан пользователь
    feed_subs = await db.subscription.find_many(
        where={"user_id": user.id},
        select={"feed_id": True}
    )
    feed_ids = [sub.feed_id for sub in feed_subs]

    # 2. Получаем ID тем, на которые подписан пользователь
    theme_subs = await db.theme_subscription.find_many(
        where={"user_id": user.id},
        select={"theme_id": True}
    )
    theme_ids = [sub.theme_id for sub in theme_subs]

    # 3. Формируем динамическое условие OR для Prisma
    or_conditions = []
    if feed_ids:
        or_conditions.append({"feed_id": {"in": feed_ids}})
    if theme_ids:
        or_conditions.append({"themes": {"some": {"id": {"in": theme_ids}}}})

    # Если у пользователя нет ни одной подписки, возвращаем пустой список
    if not or_conditions:
        return {"data": [], "page": pagination.page, "size": pagination.size, "total": 0}

    # 4. Выполняем запрос к БД
    articles = await db.article.find_many(
        where={"OR": or_conditions},
        include={
            "feed": {"select": {"id": True, "title": True}}, # Чтобы фронтенд знал источник
            "themes": {"select": {"id": True, "name": True}} # Чтобы показать теги статьи
        },
        order={"published_at": "desc"},
        skip=pagination.skip,
        take=pagination.size
    )

    # 5. (Опционально) Получаем общее количество для пагинации
    total = await db.article.count(where={"OR": or_conditions})

    return {
        "data": articles,
        "page": pagination.page,
        "size": pagination.size,
        "total": total
    }