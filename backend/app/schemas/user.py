from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from prisma.enums import Role


class UserRegister(BaseModel):
    """Схема для регистрации нового пользователя."""

    email: EmailStr = Field(..., description="Email пользователя")
    password: str = Field(..., min_length=6, max_length=128, description="Пароль")
    name: str | None = Field(None, min_length=1, max_length=100)


class UserResponse(BaseModel):
    """Публичная информация о пользователе (без пароля)."""

    id: str
    email: EmailStr
    name: str | None = None
    role: Role = Role.user
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=6, max_length=128)


class UserLogin(BaseModel):
    """
    Схема для логина (если не используется OAuth2PasswordRequestForm).
    В текущей реализации используется form-data через OAuth2PasswordRequestForm,
    но эта схема может пригодиться для JSON-логина.
    """

    email: EmailStr
    password: str
