import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, status
import httpx
from pydantic import BaseModel, HttpUrl, Field
from prisma import types
from prisma.errors import UniqueViolationError

from app.api.deps import PaginationParams, get_admin_user
from app.core.cache import get_or_set_json, invalidate_cache, make_cache_key
from app.db import db
from app.schemas.feed import FeedCreate
from app.services.rss_parser import fetch_and_parse_feed

from app.services.news_comparison_service import (
    process_new_articles_for_matching,
)

router = APIRouter()


class FeedUpdate(BaseModel):
    url: HttpUrl | None = None
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None


@router.get("")
@router.get("/")
async def list_sources(
    q: str | None = Query(None, min_length=1),
    pagination: PaginationParams = Depends(),
):
    where: types.FeedWhereInput = {}
    if q:
        where["OR"] = [
            {"title": {"contains": q, "mode": "insensitive"}},
            {"description": {"contains": q, "mode": "insensitive"}},
        ]
    params = {"q": q, "page": pagination.page, "limit": pagination.limit}

    async def load_sources():
        sources, total = await asyncio.gather(
            db.feed.find_many(
                where=where,
                order={"title": "asc"},
                skip=pagination.skip,
                take=pagination.limit,
            ),
            db.feed.count(where=where),
        )
        return {
            "data": sources,
            "page": pagination.page,
            "limit": pagination.limit,
            "total": total,
        }

    return await get_or_set_json(
        make_cache_key("sources:list", params),
        load_sources,
    )


@router.get("/{source_id}")
async def get_source(source_id: str):
    async def load_source():
        return await db.feed.find_unique(where={"id": source_id})

    source = await get_or_set_json(
        make_cache_key("sources:detail", {"source_id": source_id}),
        load_source,
    )
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return source


@router.post(
    "", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_admin_user)]
)
@router.post(
    "/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_admin_user)]
)
async def add_source(feed_data: FeedCreate):
    new_article_ids = []

    async def collect_new_article_ids(article_ids):
        new_article_ids.extend(article_ids)

    try:
        new_count = await fetch_and_parse_feed(
            str(feed_data.url),
            db,
            on_new_articles=collect_new_article_ids,
        )
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Source already exists") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"Failed to fetch source: {exc}"
        ) from exc

    source = await db.feed.find_unique(where={"url": str(feed_data.url)})
    if source is None:
        raise HTTPException(
            status_code=500,
            detail="Parsed source was not persisted",
        )
    if feed_data.title or feed_data.description:
        updates: types.FeedUpdateInput = {}
        if feed_data.title:
            updates["title"] = feed_data.title
        if feed_data.description is not None:
            updates["description"] = feed_data.description
        source = await db.feed.update(
            where={"id": source.id},
            data=updates,
        )

    matching_summary = await process_new_articles_for_matching(
        db,
        new_article_ids,
    )
    await invalidate_cache(
        "sources:list",
        "sources:detail",
        "articles:list",
        "articles:detail",
    )
    return {
        "source": source,
        "new_articles": new_count,
        "matching": matching_summary,
    }


@router.patch(
    "/{source_id}",
    dependencies=[Depends(get_admin_user)],
)
async def update_source(source_id: str, changes: FeedUpdate):
    source = await db.feed.find_unique(where={"id": source_id})
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    updates: types.FeedUpdateInput = {}
    provided_fields = changes.model_fields_set
    if "url" in provided_fields:
        if changes.url is None:
            raise HTTPException(status_code=422, detail="url cannot be null")
        updates["url"] = str(changes.url)
    if "title" in provided_fields:
        if changes.title is None:
            raise HTTPException(status_code=422, detail="title cannot be null")
        updates["title"] = changes.title
    if "description" in provided_fields:
        updates["description"] = changes.description
    if not updates:
        return source
    try:
        updated_source = await db.feed.update(where={"id": source_id}, data=updates)
    except UniqueViolationError as exc:
        raise HTTPException(
            status_code=409, detail="Source URL already exists"
        ) from exc
    await invalidate_cache(
        "sources:list",
        "sources:detail",
        "articles:list",
        "articles:detail",
    )
    return updated_source


@router.delete(
    "/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_admin_user)],
)
async def delete_source(source_id: str):
    source = await db.feed.find_unique(where={"id": source_id})
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    await db.feed.delete(where={"id": source_id})
    await invalidate_cache(
        "sources:list",
        "sources:detail",
        "articles:list",
        "articles:detail",
    )


@router.get("/{source_id}/stats")
async def get_source_stats(source_id: str):
    source = await db.feed.find_unique(where={"id": source_id})
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return {
        "source_id": source_id,
        "articles_count": await db.article.count(where={"feed_id": source_id}),
    }
