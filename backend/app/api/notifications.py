import asyncio

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import PaginationParams, get_current_user
from app.db import db

router = APIRouter()


@router.get("/me")
async def get_notifications(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    notifications, total = await asyncio.gather(
        db.notification.find_many(
            where={"user_id": user.id},
            order={"created_at": "desc"},
            skip=pagination.skip,
            take=pagination.limit,
        ),
        db.notification.count(where={"user_id": user.id}),
    )
    return {
        "data": notifications,
        "page": pagination.page,
        "limit": pagination.limit,
        "total": total,
    }


@router.patch("/me/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    user=Depends(get_current_user),
):
    notification = await db.notification.find_unique(where={"id": notification_id})
    if not notification or notification.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    return await db.notification.update(
        where={"id": notification_id},
        data={"is_read": True},
    )


@router.patch("/me/read-all")
async def mark_all_notifications_read(user=Depends(get_current_user)):
    result = await db.notification.update_many(
        where={"user_id": user.id, "is_read": False},
        data={"is_read": True},
    )
    return {"updated": result}
