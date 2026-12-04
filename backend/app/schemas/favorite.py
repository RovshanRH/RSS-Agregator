from datetime import datetime
from pydantic import BaseModel, Field
from app.schemas.base import PaginatedResponse


class FavoriteResponse(BaseModel):
    """
    Элемент списка избранного.
    Плоская структура — удобно для фронтенда.
    """
    article_id: str
    added_at: datetime

    # Данные самой статьи
    title: str
    link: str
    summary: str | None
    published_at: datetime
    feed_title: str | None = Field(None, description="Название источника")
    feed_id: str | None = None


class FavoriteListResponse(PaginatedResponse[FavoriteResponse]):
    """Ответ со списком избранного и пагинацией."""
    pass