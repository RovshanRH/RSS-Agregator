from fastapi import APIRouter, Depends

from app.api.deps import get_admin_user
from app.db import db
from app.services.rss_parser import fetch_and_parse_feed

router = APIRouter()


@router.get("/health")
async def health_check():
    return {"status": "ok"}


@router.get("/system/rss/refresh")
async def refresh_rss_feeds(_admin=Depends(get_admin_user)):
    feeds = await db.feed.find_many()
    refreshed = 0
    added_articles = 0
    for feed in feeds:
        added_articles += await fetch_and_parse_feed(feed.url, db)
        refreshed += 1
    return {"refreshed_sources": refreshed, "new_articles": added_articles}
