from fastapi import APIRouter, HTTPException, status, Depends
from prisma.errors import UniqueViolationError
from app.api.deps import get_current_user, PaginationParams
from app.schemas.favorite import FavoriteResponse
from app.db import db

router = APIRouter()


@router.get("/", response_model=list[FavoriteResponse])
async def get_my_favorites(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends()
):
    favorites = await db.favorite.find_many(
        where={"user_id": user.id},
        include={
            "article": {
                "include": {
                    "feed": True
                }
            }
        },
        order={"added_at": "desc"},
        skip=pagination.skip,
        take=pagination.size
    )

    result = []

    for fav in favorites:
        result.append(
            FavoriteResponse(
                article_id=fav.article_id,
                added_at=fav.added_at,
                title=fav.article.title,
                link=fav.article.link,
                summary=fav.article.summary,
                published_at=fav.article.published_at,
                feed_title=(
                    fav.article.feed.title
                    if fav.article.feed else None
                ),
                feed_id=fav.article.feed_id
            )
        )

    return result



@router.post("/{article_id}", status_code=status.HTTP_201_CREATED)
async def add_to_favorites(
    article_id: str,
    user=Depends(get_current_user)
):
    # 1. Проверяем, существует ли статья
    article = await db.article.find_unique(where={"id": article_id})
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found"
        )

    # 2. Пытаемся создать запись в избранном
    try:
        await db.favorite.create(
            data={
                "user_id": user.id,
                "article_id": article_id
            }
        )
    except UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Article is already in favorites"
        )

    return {"message": "Article added to favorites"}


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_favorites(
    article_id: str,
    user=Depends(get_current_user)
):
    try:
        await db.favorite.delete(
            where={
                "user_id_article_id": {
                    "user_id": user.id,
                    "article_id": article_id
                }
            }
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found in favorites"
        )
    
    return None