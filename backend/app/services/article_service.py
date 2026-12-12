import asyncio
from datetime import datetime

from prisma import types

from app.db import db


async def list_articles(
    *,
    page: int,
    limit: int,
    source_id: str | None = None,
    theme_id: str | None = None,
    q: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    sort: str = "datetime_desc",
    source_ids: list[str] | None = None,
    theme_ids: list[str] | None = None,
):
    where: types.ArticleWhereInput = {}
    conditions: list[types.ArticleWhereInputRecursive1] = []
    if source_id:
        conditions.append({"feed_id": source_id})
    if theme_id:
        conditions.append({"themes": {"some": {"id": theme_id}}})
    if source_ids is not None or theme_ids is not None:
        subscribed_conditions: list[types.ArticleWhereInputRecursive2] = []
        if source_ids:
            subscribed_conditions.append({"feed_id": {"in": source_ids}})
        if theme_ids:
            subscribed_conditions.append(
                {"themes": {"some": {"id": {"in": theme_ids}}}}
            )
        if not subscribed_conditions:
            return {"data": [], "page": page, "limit": limit, "total": 0}
        conditions.append({"OR": subscribed_conditions})

    if q:
        conditions.append(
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
        date_filter: types.DateTimeFilter = {}
        if from_date:
            date_filter["gte"] = from_date
        if to_date:
            date_filter["lte"] = to_date
        conditions.append({"published_at": date_filter})
    if conditions:
        where["AND"] = conditions

    include: types.ArticleInclude = {"feed": True, "themes": True}
    order: types.ArticleOrderByInput | None = None
    skip = 0
    take = None
    if sort.startswith("datetime_"):
        order = {"published_at": "asc" if sort == "datetime_asc" else "desc"}
        skip = (page - 1) * limit
        take = limit
    articles, total = await asyncio.gather(
        db.article.find_many(
            where=where,
            include=include,
            order=order,
            skip=skip,
            take=take,
        ),
        db.article.count(where=where),
    )

    if sort in {"source", "theme"}:
        article_rows = []
        for article in articles:
            feed = article.feed
            if feed is None:
                raise RuntimeError("Article source relation was not loaded")
            themes = article.themes
            if themes is None:
                raise RuntimeError("Article themes relation was not loaded")
            article_rows.append((article, feed, themes))
        if sort == "source":
            article_rows.sort(
                key=lambda row: (row[1].title.lower(), row[0].title.lower())
            )
        else:
            article_rows.sort(
                key=lambda row: (
                    min((theme.name.lower() for theme in row[2]), default=""),
                    row[0].title.lower(),
                )
            )
        page_rows = article_rows[(page - 1) * limit : page * limit]
        articles = [row[0] for row in page_rows]

    return {"data": articles, "page": page, "limit": limit, "total": total}
