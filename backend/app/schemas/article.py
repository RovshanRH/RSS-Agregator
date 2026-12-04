from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

from app.schemas.feed import FeedResponse
from app.schemas.theme import ThemeResponse
from app.schemas.base import PaginatedResponse


class ArticleResponse(BaseModel):
    """Полная информация о статье."""
    id: str
    feed_id: str
    title: str
    link: str
    summary: str | None
    published_at: datetime
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class ArticleWithRelations(ArticleResponse):
    """
    Статья с вложенными связями: источник и темы.
    Используется в ленте пользователя и в списке избранного.
    """
    feed: FeedResponse | None = None
    themes: list[ThemeResponse] = []
    is_favorite: bool = Field(default=False, description="Добавлена ли статья в избранное")


class ArticleListResponse(PaginatedResponse[ArticleWithRelations]):
    """Ответ со списком статей и пагинацией."""
    pass