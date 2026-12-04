from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ThemeCreate(BaseModel):
    """Схема для создания новой темы."""
    name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Название темы"
    )
    keywords: list[str] = Field(
        default_factory=list,
        description="Ключевые слова для определения статей по теме"
    )


class ThemeResponse(BaseModel):
    """Публичная информация о теме."""
    id: str
    name: str
    keywords: list[str] = Field(default_factory=list)
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class ThemeSubscriptionResponse(BaseModel):
    """Схема темы в списке подписок пользователя."""
    id: str
    name: str

    model_config = ConfigDict(from_attributes=True)