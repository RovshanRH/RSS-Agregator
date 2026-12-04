from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from prisma import Prisma
from app.db import db
from app.services.rss_parser import fetch_and_parse_feed
from app.api.deps import get_current_user

router = APIRouter()

class FeedCreate(BaseModel):
    url: HttpUrl

@router.post("/")
async def add_feed(feed_data: FeedCreate):
    try:
        # Вызываем сервис парсинга
        new_count = await fetch_and_parse_feed(str(feed_data.url), db)
        return {"message": "Feed added", "new_articles": new_count}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse feed: {str(e)}")

@router.get("/")
async def get_my_feeds(user=Depends(get_current_user)):
    # Теперь у нас есть доступ к user.id
    feeds = await db.feed.find_many(
        where={"subscribers": {"some": {"user_id": user.id}}}
    )
    return feeds