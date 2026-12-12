from fastapi import APIRouter, Depends, HTTPException, status
from prisma.errors import UniqueViolationError

from app.api.deps import PaginationParams, get_admin_user
from app.core.cache import get_or_set_json, invalidate_cache, make_cache_key
from app.db import db
from app.schemas.theme import ThemeCreate, ThemeResponse

router = APIRouter()


@router.get("/", response_model=list[ThemeResponse])
@router.get("", response_model=list[ThemeResponse])
async def get_all_themes(pagination: PaginationParams = Depends()):
    params = {"page": pagination.page, "limit": pagination.limit}

    async def load_themes():
        return await db.theme.find_many(
            order={"name": "asc"},
            skip=pagination.skip,
            take=pagination.limit,
        )

    return await get_or_set_json(
        make_cache_key("themes:list", params),
        load_themes,
    )


@router.get("/{theme_id}", response_model=ThemeResponse)
async def get_theme(theme_id: str):
    async def load_theme():
        return await db.theme.find_unique(where={"id": theme_id})

    theme = await get_or_set_json(
        make_cache_key("themes:detail", {"theme_id": theme_id}),
        load_theme,
    )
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
        theme = await db.theme.create(data={"name": theme_data.name})
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Theme already exists") from exc
    await invalidate_cache(
        "themes:list",
        "themes:detail",
        "articles:list",
        "articles:detail",
    )
    return theme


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
        updated_theme = await db.theme.update(
            where={"id": theme_id},
            data={"name": theme_data.name},
        )
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Theme already exists") from exc
    await invalidate_cache(
        "themes:list",
        "themes:detail",
        "articles:list",
        "articles:detail",
    )
    return updated_theme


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
    await invalidate_cache(
        "themes:list",
        "themes:detail",
        "articles:list",
        "articles:detail",
    )
