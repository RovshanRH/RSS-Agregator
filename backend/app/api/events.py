from fastapi import APIRouter, Depends, HTTPException, Query
from prisma import types

from app.api.deps import PaginationParams
from app.db import db

import asyncio


router = APIRouter()


EVENT_INCLUDE = {
    "articles": {
        "include": {
            "article": {
                "include": {
                    "feed": True,
                    "themes": True,
                }
            }
        }
    },
    "themes": {
        "include": {
            "theme": True,
        }
    },
}


def get_value(obj, field: str, default=None):
    """Получает значение из Prisma-модели или словаря."""
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(field, default)

    return getattr(obj, field, default)


def get_accepted_links(event):
    """Возвращает только подтверждённые связи события со статьями."""
    links = get_value(event, "articles", []) or []

    result = []

    for link in links:
        review_status = get_value(link, "review_status")
        review_status = getattr(review_status, "value", review_status)

        if (
            review_status == "accepted"
            and get_value(link, "article") is not None
        ):
            result.append(link)

    return result


def get_event_themes(event):
    """Формирует список тематик события."""
    event_themes = get_value(event, "themes", []) or []

    result = []

    for item in event_themes:
        theme = get_value(item, "theme")

        if theme is None:
            continue

        result.append({
            "id": get_value(theme, "id"),
            "name": get_value(theme, "name"),
        })

    return result


def serialize_event_list_item(event):
    """Формирует компактное представление события для списка."""
    links = get_accepted_links(event)

    sources = set()

    for link in links:
        article = get_value(link, "article")
        feed = get_value(article, "feed")

        source_title = get_value(feed, "title")

        if source_title:
            sources.add(source_title)

    return {
        "id": event.id,
        "title": event.title,
        "summary": event.summary,
        "occurred_at": event.occurred_at,
        "created_at": event.created_at,
        "article_count": len(links),
        "sources": sorted(sources),
        "themes": get_event_themes(event),
    }


def serialize_event_article(link):
    """Формирует представление публикации внутри события."""
    article = get_value(link, "article")

    if article is None:
        return None

    feed = get_value(article, "feed")

    themes = get_value(article, "themes", []) or []

    return {
        "id": get_value(article, "id"),
        "title": get_value(article, "title"),
        "link": get_value(article, "link"),
        "summary": get_value(article, "summary"),
        "published_at": get_value(article, "published_at"),
        "source": {
            "id": get_value(feed, "id"),
            "title": get_value(feed, "title"),
            "source_type": get_value(feed, "source_type"),
        } if feed else None,
        "themes": [
            {
                "id": get_value(theme, "id"),
                "name": get_value(theme, "name"),
            }
            for theme in themes
        ],
        "match_score": get_value(link, "match_score"),
        "match_method": get_value(link, "match_method"),
    }


@router.get("/")
async def get_events(
    theme_id: str | None = None,
    q: str | None = Query(None, min_length=1, max_length=200),
    pagination: PaginationParams = Depends(),
):
    """
    Получает список новостных событий.

    Возвращает только события, в которых есть
    хотя бы одна подтверждённая публикация.
    """

    conditions: list[types.NewsEventWhereInput] = [
        {
            "articles": {
                "some": {
                    "review_status": "accepted",
                }
            }
        }
    ]

    if theme_id:
        conditions.append({
            "themes": {
                "some": {
                    "theme_id": theme_id,
                }
            }
        })

    if q:
        conditions.append({
            "OR": [
                {
                    "title": {
                        "contains": q,
                        "mode": "insensitive",
                    }
                },
                {
                    "summary": {
                        "contains": q,
                        "mode": "insensitive",
                    }
                },
            ]
        })

    where: types.NewsEventWhereInput = {
        "AND": conditions,
    }

    events, total = await asyncio.gather(
        db.newsevent.find_many(
            where=where,
            include=EVENT_INCLUDE,
            order={"created_at": "desc"},
            skip=pagination.skip,
            take=pagination.limit,
        ),
        db.newsevent.count(where=where),
    )

    return {
        "data": [
            serialize_event_list_item(event)
            for event in events
        ],
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.get("/{event_id}")
async def get_event_details(event_id: str):
    """Получает подробности события и все его подтверждённые публикации."""

    event = await db.newsevent.find_unique(
        where={"id": event_id},
        include=EVENT_INCLUDE,
    )

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="News event not found",
        )

    articles = [
        serialize_event_article(link)
        for link in get_accepted_links(event)
    ]

    articles = [
        article
        for article in articles
        if article is not None
    ]

    return {
        "id": event.id,
        "title": event.title,
        "summary": event.summary,
        "occurred_at": event.occurred_at,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
        "themes": get_event_themes(event),
        "article_count": len(articles),
        "articles": articles,
    }
