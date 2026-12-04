from fastapi import APIRouter, Depends, HTTPException, status
from prisma.errors import UniqueViolationError

from app.api.deps import PaginationParams, get_admin_user, get_current_user
from app.db import db
from app.schemas.theme import ThemeCreate, ThemeResponse, ThemeSubscriptionResponse

router = APIRouter()


@router.get("/", response_model=list[ThemeResponse])
@router.get("", response_model=list[ThemeResponse])
async def get_all_themes(pagination: PaginationParams = Depends()):
    return await db.theme.find_many(
        order={"name": "asc"},
        skip=pagination.skip,
        take=pagination.limit,
    )


@router.get("/my", response_model=list[ThemeSubscriptionResponse])
async def get_my_subscribed_themes(
    user=Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    subscriptions = await db.themesubscription.find_many(
        where={"user_id": user.id},
        include={"theme": True},
        skip=pagination.skip,
        take=pagination.limit,
    )
    return [subscription.theme for subscription in subscriptions]


@router.get("/{theme_id}", response_model=ThemeResponse)
async def get_theme(theme_id: str):
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    return theme


@router.post(
    "/",
    response_model=ThemeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_admin_user)],
)
@router.post(
    "",
    response_model=ThemeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_admin_user)],
)
async def create_theme(theme_data: ThemeCreate):
    try:
        return await db.theme.create(data={"name": theme_data.name})
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Theme already exists") from exc


@router.patch(
    "/{theme_id}",
    response_model=ThemeResponse,
    dependencies=[Depends(get_admin_user)],
)
async def update_theme(
    theme_id: str,
    theme_data: ThemeCreate,
):
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    try:
        return await db.theme.update(
            where={"id": theme_id},
            data={"name": theme_data.name},
        )
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Theme already exists") from exc


@router.delete(
    "/{theme_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_admin_user)],
)
async def delete_theme(theme_id: str):
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    await db.theme.delete(where={"id": theme_id})


@router.post("/{theme_id}/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe_to_theme(theme_id: str, user=Depends(get_current_user)):
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")
    existing = await db.themesubscription.find_unique(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
    if existing:
        raise HTTPException(status_code=409, detail="Already subscribed to this theme")
    await db.themesubscription.create(data={"user_id": user.id, "theme_id": theme_id})
    return {"message": f"Subscribed to theme: {theme.name}"}


@router.delete("/{theme_id}/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe_from_theme(theme_id: str, user=Depends(get_current_user)):
    existing = await db.themesubscription.find_unique(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Subscription not found")
    await db.themesubscription.delete(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
