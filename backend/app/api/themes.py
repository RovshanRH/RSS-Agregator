from fastapi import APIRouter, HTTPException, status, Depends
from app.schemas.theme import (
    ThemeCreate,
    ThemeResponse,
    ThemeSubscriptionResponse
)
from app.api.deps import get_current_user
from app.db import db

router = APIRouter()


@router.get("/", response_model=list[ThemeResponse])
async def get_all_themes():
    """Получить список всех тем, отсортированных по названию."""
    themes = await db.theme.find_many(
        order={"name": "asc"}
    )
    return themes


@router.get("/my", response_model=list[ThemeSubscriptionResponse])
async def get_my_subscribed_themes(user=Depends(get_current_user)):
    """Получить список тем, на которые подписан текущий пользователь."""
    subscriptions = await db.themesubscription.find_many(
        where={"user_id": user.id},
        include={"theme": True}
    )
    # Возвращаем только данные тем, без лишней информации о подписке
    return [sub.theme for sub in subscriptions]


@router.get("/{theme_id}", response_model=ThemeResponse)
async def get_theme(theme_id: str):
    """Получить тему по ID."""
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Theme with id {theme_id} not found"
        )
    return theme


@router.post(
    "/",
    response_model=ThemeResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_theme(theme_data: ThemeCreate):
    """Создать новую тему."""

    # Проверяем, нет ли уже такой темы
    existing = await db.theme.find_unique(
        where={"name": theme_data.name}
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Theme '{theme_data.name}' already exists"
        )

    # Очищаем ключевые слова от пробелов и пустых значений
    keywords = list(dict.fromkeys(
        keyword.strip()
        for keyword in theme_data.keywords
        if keyword.strip()
    ))

    theme = await db.theme.create(
        data={
            "name": theme_data.name.strip(),
            "keywords": keywords
        }
    )

    return theme

# Функционал для подписок на темы


@router.post("/{theme_id}/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe_to_theme(theme_id: str, user=Depends(get_current_user)):
    """Подписаться на тему."""
    # Проверяем, существует ли тема
    theme = await db.theme.find_unique(where={"id": theme_id})
    if not theme:
        raise HTTPException(status_code=404, detail="Theme not found")

    # Проверяем, не подписан ли уже
    existing = await db.themesubscription.find_unique(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
    if existing:
        raise HTTPException(status_code=409, detail="Already subscribed to this theme")

    # Создаём подписку
    await db.themesubscription.create(
        data={"user_id": user.id, "theme_id": theme_id}
    )
    return {"message": f"Subscribed to theme: {theme.name}"}


@router.delete("/{theme_id}/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe_from_theme(theme_id: str, user=Depends(get_current_user)):
    """Отписаться от темы."""
    await db.themesubscription.delete(
        where={"user_id_theme_id": {"user_id": user.id, "theme_id": theme_id}}
    )
    return None