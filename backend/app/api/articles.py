from fastapi import APIRouter, Depends, Query
from app.api.deps import get_current_user, PaginationParams
from app.db import db

router = APIRouter()


@router.get("/my-feed")
async def get_my_aggregated_feed(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
    q: str | None = Query(default=None, max_length=200)
):
    # 1. Получаем подписки на источники
    feed_subs = await db.subscription.find_many(
        where={"user_id": user.id}
    )

    feed_ids = [sub.feed_id for sub in feed_subs]

    # 2. Получаем подписки на темы
    theme_subs = await db.themesubscription.find_many(
        where={"user_id": user.id}
    )

    theme_ids = [sub.theme_id for sub in theme_subs]

    # 3. Формируем условия персональной ленты
    or_conditions = []

    if feed_ids:
        or_conditions.append({
            "feed_id": {"in": feed_ids}
        })

    if theme_ids:
        or_conditions.append({
            "themes": {
                "some": {
                    "id": {"in": theme_ids}
                }
            }
        })

    # 4. Если нет подписок, возвращаем пустой список
    if not or_conditions:
        return {
            "data": [],
            "page": pagination.page,
            "size": pagination.size,
            "total": 0
        }

    # 5. Формируем условие поиска
    where = {"OR": or_conditions}

    search = (q or "").strip()

    if search:
        where = {
            "AND": [
                {"OR": or_conditions},
                {
                    "OR": [
                        {
                            "title": {
                                "contains": search
                            }
                        },
                        {
                            "summary": {
                                "contains": search
                            }
                        }
                    ]
                }
            ]
        }

    # 6. Получаем новости
    articles = await db.article.find_many(
        where=where,
        include={
            "feed": True,
            "themes": True
        },
        order={"published_at": "desc"},
        skip=pagination.skip,
        take=pagination.size
    )

    # 7. Считаем общее количество
    total = await db.article.count(
        where=where
    )

    return {
        "data": articles,
        "page": pagination.page,
        "size": pagination.size,
        "total": total
    }
