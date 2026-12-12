import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from prisma import types
from prisma.errors import UniqueViolationError

from app.api.deps import PaginationParams, get_current_user
from app.db import db

router = APIRouter()


class FavoriteCreate(BaseModel):
    article_id: str


@router.get("/viewed")
async def get_viewed_articles(
    user_id: str | None = None,
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    if user_id and user_id != user.id:
        raise HTTPException(
            status_code=403, detail="Cannot view another user's history"
        )
    include: types.ArticleViewInclude = {
        "article": {"include": {"feed": True, "themes": True}}
    }
    views, total = await asyncio.gather(
        db.articleview.find_many(
            where={"user_id": user.id},
            include=include,
            order={"viewed_at": "desc"},
            skip=pagination.skip,
            take=pagination.limit,
        ),
        db.articleview.count(where={"user_id": user.id}),
    )
    data = []
    for item in views:
        if item.article is None:
            raise HTTPException(
                status_code=500, detail="Viewed article relation is missing"
            )
        data.append({"viewed_at": item.viewed_at, "article": item.article})
    return {
        "data": data,
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.get("")
@router.get("/")
async def get_my_favorites(
    user_id: str | None = None,
    source_id: str | None = None,
    theme_id: str | None = None,
    sort: str = "datetime_desc",
    q: str | None = None,
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    if user_id and user_id != user.id:
        raise HTTPException(
            status_code=403, detail="Cannot view another user's favorites"
        )
    if sort not in {"datetime_asc", "datetime_desc", "theme", "source"}:
        raise HTTPException(status_code=422, detail="Invalid sort value")
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="'from' must be before 'to'")

    article_where: types.ArticleWhereInput = {}
    article_conditions: list[types.ArticleWhereInputRecursive1] = []
    if source_id:
        article_conditions.append({"feed_id": source_id})
    if theme_id:
        article_conditions.append({"themes": {"some": {"id": theme_id}}})
    if q:
        article_conditions.append(
            {
                "OR": [
                    {"title": {"contains": q, "mode": "insensitive"}},
                    {"summary": {"contains": q, "mode": "insensitive"}},
                    {"feed": {"is": {"title": {"contains": q, "mode": "insensitive"}}}},
                    {
                        "themes": {
                            "some": {"name": {"contains": q, "mode": "insensitive"}}
                        }
                    },
                ]
            }
        )
    if from_date or to_date:
        published_filter: types.DateTimeFilter = {}
        if from_date:
            published_filter["gte"] = from_date
        if to_date:
            published_filter["lte"] = to_date
        article_conditions.append({"published_at": published_filter})
    if article_conditions:
        article_where["AND"] = article_conditions

    where: types.FavoriteWhereInput = {"user_id": user.id}
    if article_conditions:
        where["article"] = {"is": dict(article_where)}
    include: types.FavoriteInclude = {
        "article": {"include": {"feed": True, "themes": True}}
    }
    favorites, total = await asyncio.gather(
        db.favorite.find_many(where=where, include=include),
        db.favorite.count(where=where),
    )

    favorite_rows = []
    for favorite in favorites:
        article = favorite.article
        if article is None:
            raise HTTPException(
                status_code=500, detail="Favorite article relation is missing"
            )
        feed = article.feed
        if feed is None:
            raise HTTPException(
                status_code=500, detail="Article source relation is missing"
            )
        themes = article.themes
        if themes is None:
            raise HTTPException(
                status_code=500, detail="Article themes relation is missing"
            )
        favorite_rows.append((favorite, article, feed, themes))

    if sort in {"datetime_asc", "datetime_desc"}:
        favorite_rows.sort(
            key=lambda row: row[1].published_at,
            reverse=sort == "datetime_desc",
        )
    elif sort == "source":
        favorite_rows.sort(key=lambda row: row[2].title.lower())
    else:
        favorite_rows.sort(
            key=lambda row: (
                min((theme.name.lower() for theme in row[3]), default=""),
                row[1].title.lower(),
            )
        )

    selected = favorite_rows[pagination.skip : pagination.skip + pagination.limit]
    return {
        "data": [
            {
                "article_id": favorite.article_id,
                "added_at": favorite.added_at,
                "title": article.title,
                "link": article.link,
                "summary": article.summary,
                "published_at": article.published_at,
                "source_id": feed.id,
                "source_title": feed.title,
                "themes": themes,
            }
            for favorite, article, feed, themes in selected
        ],
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_to_favorites(
    data: FavoriteCreate,
    user=Depends(get_current_user),
):
    article = await db.article.find_unique(where={"id": data.article_id})
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    try:
        await db.favorite.create(
            data={"user_id": user.id, "article_id": data.article_id}
        )
    except UniqueViolationError as exc:
        raise HTTPException(
            status_code=409, detail="Article is already in favorites"
        ) from exc
    return {"message": "Article added to favorites"}


@router.post(
    "/{article_id}", status_code=status.HTTP_201_CREATED, include_in_schema=False
)
async def add_to_favorites_legacy(article_id: str, user=Depends(get_current_user)):
    return await add_to_favorites(FavoriteCreate(article_id=article_id), user)


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_favorites(
    article_id: str,
    user=Depends(get_current_user),
):
    existing = await db.favorite.find_unique(
        where={"user_id_article_id": {"user_id": user.id, "article_id": article_id}}
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found in favorites")
    await db.favorite.delete(
        where={"user_id_article_id": {"user_id": user.id, "article_id": article_id}}
    )
