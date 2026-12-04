from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    """Ответ при успешной аутентификации или обновлении токенов."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    """Запрос на обновление access-токена."""
    refresh_token: str = Field(..., description="Действующий refresh-токен")


class LogoutRequest(BaseModel):
    """Запрос на выход с текущего устройства."""
    refresh_token: str = Field(..., description="Refresh-токен текущей сессии")
