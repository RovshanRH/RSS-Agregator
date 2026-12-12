import asyncio
from datetime import datetime, timezone
import logging
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AliasChoices, BaseModel, Field, HttpUrl
from prisma import types
from prisma.errors import UniqueViolationError

from app.api.deps import (
    PaginationParams,
    get_admin_user,
    get_current_user,
    get_optional_current_user,
)
from app.core.cache import get_or_set_json, invalidate_cache, make_cache_key
from app.core.logging_config import request_id_context
from app.db import db
from app.services.article_service import list_articles

router = APIRouter()
SORT_OPTIONS = {"datetime_asc", "datetime_desc", "theme", "source"}
activity_logger = logging.getLogger("app.user_activity")


class ArticleCreate(BaseModel):
    feed_id: str = Field(validation_alias=AliasChoices("feed_id", "source_id"))
    title: str = Field(..., min_length=1, max_length=500)
    link: HttpUrl
    summary: str | None = None
    published_at: datetime
    theme_ids: list[str] = Field(default_factory=list)


class ArticleUpdate(BaseModel):
    feed_id: str | None = Field(
        None, validation_alias=AliasChoices("feed_id", "source_id")
    )
    title: str | None = Field(None, min_length=1, max_length=500)
    link: HttpUrl | None = None
    summary: str | None = None
    published_at: datetime | None = None
    theme_ids: list[str] | None = None


def _validate_sort(sort: str):
    if sort not in SORT_OPTIONS:
        raise HTTPException(
            status_code=422,
            detail=f"sort must be one of: {', '.join(sorted(SORT_OPTIONS))}",
        )


@router.get("")
@router.get("/")
async def get_articles(
    source_id: str | None = None,
    theme_id: str | None = None,
    sort: str = "datetime_desc",
    q: str | None = None,
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
    pagination: PaginationParams = Depends(),
):
    _validate_sort(sort)
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="'from' must be before 'to'")
    params = {
        "page": pagination.page,
        "limit": pagination.limit,
        "source_id": source_id,
        "theme_id": theme_id,
        "q": q,
        "from_date": from_date,
        "to_date": to_date,
        "sort": sort,
    }

    async def load_articles():
        return await list_articles(
            page=pagination.page,
            limit=pagination.limit,
            source_id=source_id,
            theme_id=theme_id,
            q=q,
            from_date=from_date,
            to_date=to_date,
            sort=sort,
        )

    return await get_or_set_json(
        make_cache_key("articles:list", params),
        load_articles,
    )


@router.post(
    "", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_admin_user)]
)
@router.post(
    "/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_admin_user)]
)
async def create_article(article_data: ArticleCreate):
    if article_data.theme_ids:
        feed, themes = await asyncio.gather(
            db.feed.find_unique(where={"id": article_data.feed_id}),
            db.theme.find_many(where={"id": {"in": article_data.theme_ids}}),
        )
        if not feed:
            raise HTTPException(status_code=404, detail="Source not found")
        if len(themes) != len(set(article_data.theme_ids)):
            raise HTTPException(status_code=404, detail="One or more themes not found")
    else:
        feed = await db.feed.find_unique(where={"id": article_data.feed_id})
    if not feed:
        raise HTTPException(status_code=404, detail="Source not found")
    data: types.ArticleCreateInput = {
        "feed_id": article_data.feed_id,
        "title": article_data.title,
        "link": str(article_data.link),
        "summary": article_data.summary,
        "published_at": article_data.published_at,
    }
    if article_data.theme_ids:
        data["themes"] = {"connect": [{"id": item} for item in article_data.theme_ids]}
    include: types.ArticleInclude = {"feed": True, "themes": True}
    try:
        article = await db.article.create(
            data=data,
            include=include,
        )
    except UniqueViolationError as exc:
        raise HTTPException(
            status_code=409, detail="Article link already exists"
        ) from exc
    await invalidate_cache("articles:list", "articles:detail")
    return article


@router.get("/my-feed")
async def get_my_feed(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    feed_subscriptions, theme_subscriptions = await asyncio.gather(
        db.subscription.find_many(where={"user_id": user.id}),
        db.themesubscription.find_many(where={"user_id": user.id}),
    )
    return await list_articles(
        page=pagination.page,
        limit=pagination.limit,
        sort="datetime_desc",
        source_ids=[subscription.feed_id for subscription in feed_subscriptions],
        theme_ids=[subscription.theme_id for subscription in theme_subscriptions],
    )


@router.get("/{article_id}")
async def get_article(
    article_id: str,
    user=Depends(get_optional_current_user),
):
    async def load_article():
        include: types.ArticleInclude = {"feed": True, "themes": True}
        return await db.article.find_unique(
            where={"id": article_id},
            include=include,
        )

    article = await get_or_set_json(
        make_cache_key("articles:detail", {"article_id": article_id}),
        load_article,
    )
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    if user:
        await db.articleview.upsert(
            where={
                "user_id_article_id": {
                    "user_id": user.id,
                    "article_id": article_id,
                }
            },
            data={
                "create": {"user_id": user.id, "article_id": article_id},
                "update": {"viewed_at": datetime.now(timezone.utc)},
            },
        )
        feed = article.get("feed") if isinstance(article, dict) else article.feed
        feed_url = (
            feed.get("url")
            if isinstance(feed, dict)
            else getattr(feed, "url", None)
        )
        source_host = urlsplit(feed_url).hostname if feed_url else "unknown"
        activity_logger.info(
            "User read article user_id=%s article_id=%s source_host=%s",
            user.id,
            article_id,
            source_host,
            extra={"request_id": request_id_context.get()},
        )
    return article


@router.patch(
    "/{article_id}",
    dependencies=[Depends(get_admin_user)],
)
async def update_article(
    article_id: str,
    changes: ArticleUpdate,
):
    article = await db.article.find_unique(where={"id": article_id})
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    updates: types.ArticleUpdateInput = {}
    provided_fields = changes.model_fields_set
    if "feed_id" in provided_fields:
        if changes.feed_id is None:
            raise HTTPException(status_code=422, detail="feed_id cannot be null")
        feed = await db.feed.find_unique(where={"id": changes.feed_id})
        if not feed:
            raise HTTPException(status_code=404, detail="Source not found")
        updates["feed"] = {"connect": {"id": changes.feed_id}}
    if "title" in provided_fields:
        if changes.title is None:
            raise HTTPException(status_code=422, detail="title cannot be null")
        updates["title"] = changes.title
    if "link" in provided_fields:
        if changes.link is None:
            raise HTTPException(status_code=422, detail="link cannot be null")
        updates["link"] = str(changes.link)
    if "summary" in provided_fields:
        updates["summary"] = changes.summary
    if "published_at" in provided_fields:
        if changes.published_at is None:
            raise HTTPException(status_code=422, detail="published_at cannot be null")
        updates["published_at"] = changes.published_at
    if changes.theme_ids is not None:
        themes = await db.theme.find_many(
            where={"id": {"in": changes.theme_ids}},
        )
        if len(themes) != len(set(changes.theme_ids)):
            raise HTTPException(status_code=404, detail="One or more themes not found")
        updates["themes"] = {"set": [{"id": item} for item in changes.theme_ids]}
    if not updates:
        return article
    include: types.ArticleInclude = {"feed": True, "themes": True}
    try:
        article = await db.article.update(
            where={"id": article_id},
            data=updates,
            include=include,
        )
    except UniqueViolationError as exc:
        raise HTTPException(
            status_code=409, detail="Article link already exists"
        ) from exc
    await invalidate_cache("articles:list", "articles:detail")
    return article


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_admin_user)],
)
async def delete_article(article_id: str):
    article = await db.article.find_unique(where={"id": article_id})
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    await db.article.delete(where={"id": article_id})
    await invalidate_cache("articles:list", "articles:detail")
