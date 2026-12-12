import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from prisma import types
from prisma.errors import UniqueViolationError
from pydantic import BaseModel

from app.api.deps import PaginationParams, get_current_user
from app.core.security import get_password_hash
from app.db import db
from app.schemas.user import UserUpdate
from app.services.article_service import list_articles

router = APIRouter()


class SubscriptionRequest(BaseModel):
    source_id: str | None = None
    theme_id: str | None = None


@router.get("/me")
async def get_profile(user=Depends(get_current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "createdAt": user.createdAt,
    }


@router.patch("/me")
async def update_profile(
    changes: UserUpdate,
    user=Depends(get_current_user),
):
    updates: types.UserUpdateInput = {}
    provided_fields = changes.model_fields_set
    if "name" in provided_fields:
        updates["name"] = changes.name
    if "email" in provided_fields:
        if changes.email is None:
            raise HTTPException(status_code=422, detail="email cannot be null")
        updates["email"] = str(changes.email)
    password_changed = "password" in provided_fields
    if password_changed:
        if changes.password is None:
            raise HTTPException(status_code=422, detail="password cannot be null")
        updates["hashed_password"] = get_password_hash(changes.password)
    if not updates:
        return await get_profile(user)
    try:
        updated_user = await db.user.update(
            where={"id": user.id},
            data=updates,
        )
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Email already exists") from exc
    if updated_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if password_changed:
        await db.refreshtoken.delete_many(where={"user_id": user.id})
    return {
        "id": updated_user.id,
        "name": updated_user.name,
        "email": updated_user.email,
        "role": updated_user.role,
        "createdAt": updated_user.createdAt,
    }


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(user=Depends(get_current_user)):
    await db.user.delete(where={"id": user.id})


@router.get("/me/sources")
async def get_my_sources(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    subscriptions, total = await asyncio.gather(
        db.subscription.find_many(
            where={"user_id": user.id},
            include={"feed": True},
            skip=pagination.skip,
            take=pagination.limit,
        ),
        db.subscription.count(where={"user_id": user.id}),
    )
    return {
        "data": [item.feed for item in subscriptions],
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.post("/me/sources", status_code=status.HTTP_201_CREATED)
async def subscribe_to_source(
    request: SubscriptionRequest,
    user=Depends(get_current_user),
):
    if not request.source_id or request.theme_id:
        raise HTTPException(
            status_code=422,
            detail="Provide source_id only",
        )
    source = await db.feed.find_unique(where={"id": request.source_id})
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    existing = await db.subscription.find_unique(
        where={
            "user_id_feed_id": {
                "user_id": user.id,
                "feed_id": request.source_id,
            }
        }
    )
    if existing:
        raise HTTPException(status_code=409, detail="Already subscribed to this source")
    await db.subscription.create(
        data={"user_id": user.id, "feed_id": request.source_id}
    )
    return {"message": "Subscribed to source", "source_id": request.source_id}


@router.delete("/me/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe_from_source(source_id: str, user=Depends(get_current_user)):
    subscription = await db.subscription.find_unique(
        where={"user_id_feed_id": {"user_id": user.id, "feed_id": source_id}}
    )
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    await db.subscription.delete(
        where={"user_id_feed_id": {"user_id": user.id, "feed_id": source_id}}
    )


@router.get("/me/themes")
async def get_my_themes(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    subscriptions, total = await asyncio.gather(
        db.themesubscription.find_many(
            where={"user_id": user.id},
            include={"theme": True},
            skip=pagination.skip,
            take=pagination.limit,
        ),
        db.themesubscription.count(where={"user_id": user.id}),
    )
    return {
        "data": [item.theme for item in subscriptions],
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.post("/me/themes", status_code=status.HTTP_201_CREATED)
async def subscribe_to_theme(
    request: SubscriptionRequest,
    user=Depends(get_current_user),
):
    if not request.theme_id or request.source_id:
        raise HTTPException(
            status_code=422,
            detail="Provide theme_id only",
        )
    theme = await db.theme.find_unique(where={"id": request.theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    existing = await db.themesubscription.find_unique(
        where={
            "user_id_theme_id": {
                "user_id": user.id,
                "theme_id": request.theme_id,
            }
        }
    )
    if existing:
        raise HTTPException(status_code=409, detail="Already subscribed to this theme")
    await db.themesubscription.create(
        data={"user_id": user.id, "theme_id": request.theme_id}
    )
    return {"message": "Subscribed to theme", "theme_id": request.theme_id}


@router.delete("/me/themes/{theme_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe_from_theme(theme_id: str, user=Depends(get_current_user)):
    subscription = await db.themesubscription.find_unique(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    await db.themesubscription.delete(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )


@router.get("/me/articles")
async def get_subscription_articles(
    filter: str = "sources",
    sort: str = "datetime_desc",
    q: str | None = None,
    from_date: datetime | None = Query(None, alias="from"),
    to_date: datetime | None = Query(None, alias="to"),
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    if filter not in {"sources", "themes"}:
        raise HTTPException(status_code=422, detail="filter must be sources or themes")
    if sort not in {"datetime_asc", "datetime_desc", "theme", "source"}:
        raise HTTPException(status_code=422, detail="Invalid sort value")
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="'from' must be before 'to'")

    source_ids: list[str] = []
    theme_ids: list[str] = []
    if filter == "sources":
        rows = await db.subscription.find_many(where={"user_id": user.id})
        source_ids = [row.feed_id for row in rows]
    else:
        rows = await db.themesubscription.find_many(where={"user_id": user.id})
        theme_ids = [row.theme_id for row in rows]
    return await list_articles(
        page=pagination.page,
        limit=pagination.limit,
        sort=sort,
        q=q,
        from_date=from_date,
        to_date=to_date,
        source_ids=source_ids,
        theme_ids=theme_ids,
    )
