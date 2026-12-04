from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from app.db import db
from app.services.rss_parser import fetch_and_parse_feed
from app.api.deps import get_current_user

router = APIRouter()


class FeedCreate(BaseModel):
    url: HttpUrl


@router.post("/")
async def add_feed(
    feed_data: FeedCreate,
    user=Depends(get_current_user)
):
    try:
        url = str(feed_data.url)

        # 1. Загружаем RSS и сохраняем новые статьи
        new_count = await fetch_and_parse_feed(url, db)

        # 2. Получаем созданный источник
        db_feed = await db.feed.find_unique(
            where={"url": url}
        )

        if not db_feed:
            raise HTTPException(
                status_code=500,
                detail="Feed was not created"
            )

        # 3. Проверяем, подписан ли уже пользователь
        existing_subscription = await db.subscription.find_first(
            where={
                "user_id": user.id,
                "feed_id": db_feed.id
            }
        )

        # 4. Создаём подписку, если её ещё нет
        if not existing_subscription:
            await db.subscription.create(
                data={
                    "user": {
                        "connect": {
                            "id": user.id
                        }
                    },
                    "feed": {
                        "connect": {
                            "id": db_feed.id
                        }
                    }
                }
            )

        # 5. Возвращаем результат
        return {
            "message": "Feed added and subscribed",
            "feed_id": db_feed.id,
            "title": db_feed.title,
            "new_articles": new_count
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to add feed: {str(e)}"
        )


@router.get("/")
async def get_my_feeds(user=Depends(get_current_user)):
    # Теперь у нас есть доступ к user.id
    feeds = await db.feed.find_many(
        where={"subscribers": {"some": {"user_id": user.id}}}
    )
    return feeds


@router.delete("/{feed_id}/subscribe")
async def unsubscribe_from_feed(
    feed_id: str,
    user=Depends(get_current_user)
):
    subscription = await db.subscription.find_first(
        where={
            "user_id": user.id,
            "feed_id": feed_id
        }
    )

    if not subscription:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    await db.subscription.delete(
        where={
            "user_id_feed_id": {
                "user_id": user.id,
                "feed_id": feed_id
            }
        }
    )

    return {"message": "Unsubscribed successfully"}
