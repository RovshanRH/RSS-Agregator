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
