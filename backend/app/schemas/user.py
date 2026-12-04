from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserRegister(BaseModel):
    """Схема для регистрации нового пользователя."""
    email: EmailStr = Field(..., description="Email пользователя")
    password: str = Field(..., min_length=6, max_length=128, description="Пароль")


class UserResponse(BaseModel):
    """Публичная информация о пользователе (без пароля)."""
    id: str
    email: EmailStr
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    """
    Схема для логина (если не используется OAuth2PasswordRequestForm).
    В текущей реализации используется form-data через OAuth2PasswordRequestForm,
    но эта схема может пригодиться для JSON-логина.
    """
    email: EmailStr
    password: str


class UserProfileResponse(BaseModel):
    """Профиль пользователя со статистикой."""

    id: str
    email: EmailStr
    createdAt: datetime

    subscriptions_count: int
    themes_count: int
    favorites_count: int

    model_config = ConfigDict(from_attributes=True)