from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl, ConfigDict


class FeedCreate(BaseModel):
    """Схема для добавления нового источника (RSS-ленты)."""

    url: HttpUrl = Field(..., description="URL RSS/Atom ленты")
    title: str | None = Field(
        None,
        min_length=1,
        max_length=200,
        description="Название (опционально, берётся из ленты)",
    )
    description: str | None = Field(None, description="Описание источника")


class FeedResponse(BaseModel):
    """Публичная информация об источнике."""

    id: str
    url: str
    title: str
    description: str | None
    last_fetched_at: datetime | None
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class FeedWithArticlesCount(FeedResponse):
    """Источник с количеством статей (для статистики)."""

    articles_count: int = Field(default=0, description="Количество статей в источнике")
