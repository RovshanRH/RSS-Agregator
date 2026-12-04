from fastapi import APIRouter, Depends, HTTPException

from app.db import db
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/themes")
async def get_comparison_themes(
    user=Depends(get_current_user)
):
    """
    Получить темы, по которым есть статьи
    в источниках, на которые подписан пользователь.
    """

    subscriptions = await db.themesubscription.find_many(
        where={"user_id": user.id},
        include={"theme": True}
    )

    result = []

    for subscription in subscriptions:
        theme = subscription.theme

        articles = await db.article.find_many(
            where={
                "themes": {
                    "some": {
                        "id": theme.id
                    }
                },
                "feed": {
                    "subscribers": {
                        "some": {
                            "user_id": user.id
                        }
                    }
                }
            },
            take=1
        )

        if articles:
            result.append(theme)

    return result


@router.get("/{theme_id}")
async def compare_articles(
    theme_id: str,
    user=Depends(get_current_user)
):
    """
    Получить публикации по теме,
    сгруппированные по источникам.
    """

    theme = await db.theme.find_unique(
        where={"id": theme_id}
    )

    if not theme:
        raise HTTPException(
            status_code=404,
            detail="Theme not found"
        )

    feeds = await db.feed.find_many(
        where={
            "subscribers": {
                "some": {
                    "user_id": user.id
                }
            }
        },
        include={
            "articles": {
                "where": {
                    "themes": {
                        "some": {
                            "id": theme_id
                        }
                    }
                },
                "order_by": {
                    "published_at": "desc"
                },
                "take": 10
            }
        }
    )

    result = []

    for feed in feeds:
        if not feed.articles:
            continue

        result.append({
            "feed_id": feed.id,
            "feed_title": feed.title,
            "editorial_orientation": (
                feed.editorial_orientation.value
                if feed.editorial_orientation
                else "UNKNOWN"
            ),
            "articles": [
                {
                    "id": article.id,
                    "title": article.title,
                    "summary": article.summary,
                    "link": article.link,
                    "published_at": article.published_at
                }
                for article in feed.articles
            ]
        })

    return {
        "theme": {
            "id": theme.id,
            "name": theme.name
        },
        "sources": result
    }
