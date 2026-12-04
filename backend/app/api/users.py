from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from prisma.errors import UniqueViolationError
from pydantic import BaseModel, EmailStr
from app.schemas.auth import LogoutRequest
from app.schemas.user import UserProfileResponse

from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
)
from app.core.config import settings
from app.db import db
from app.api.deps import get_current_user

router = APIRouter()


# ==================== Схемы запросов/ответов ====================

class UserRegister(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ==================== Эндпоинты ====================

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(user_data: UserRegister):
    """Регистрация нового пользователя."""
    # Хэшируем пароль
    hashed_password = get_password_hash(user_data.password)
    
    try:
        user = await db.user.create(
            data={
                "email": user_data.email,
                "hashed_password": hashed_password,
            }
        )
    except UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists"
        )
    
    return {"message": "User registered successfully", "user_id": user.id}


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends()
):
    """Аутентификация пользователя."""
    # 1. Проверяем credentials
    user = await db.user.find_unique(where={"email": form_data.username})
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 2. Создаём токены
    access_token = create_access_token(data={"sub": user.id})
    refresh_token = create_refresh_token(data={"sub": user.id})
    
    # 3. Извлекаем информацию об устройстве
    device_info = request.headers.get("user-agent", None)
    ip_address = request.client.host if request.client else None
    
    # 4. Сохраняем refresh-токен с информацией об устройстве
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    await db.refreshtoken.create(
        data={
            "token": refresh_token,
            "user": {
                "connect": {
                    "id": user.id
                }
            },
            "device_info": device_info,
            "ip_address": ip_address,
            "expires_at": expires_at,
        }
    )
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(token_data: RefreshTokenRequest):
    """
    Обновление access-токена с помощью refresh-токена.
    Старый refresh-токен удаляется, создаётся новый.
    """
    # 1. Проверяем refresh-токен
    try:
        payload = verify_token(token_data.refresh_token)
        user_id = payload.get("sub")
        token_type = payload.get("type")
        
        if not user_id or token_type != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # 2. Проверяем, что токен есть в БД и не истёк
    stored_token = await db.refreshtoken.find_unique(
        where={"token": token_data.refresh_token}
    )
    
    if not stored_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found"
        )
    
    if stored_token.expires_at < datetime.now(timezone.utc):
        # Токен истёк, удаляем его
        await db.refreshtoken.delete(where={"id": stored_token.id})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )
    
    # 3. Удаляем старый refresh-токен (rotation)
    await db.refreshtoken.delete(where={"id": stored_token.id})
    
    # 4. Создаём новые токены
    new_access_token = create_access_token(data={"sub": user_id})
    new_refresh_token = create_refresh_token(data={"sub": user_id})
    
    # 5. Сохраняем новый refresh-токен
    new_expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    await db.refreshtoken.create(
        data={
            "token": new_refresh_token,
            "user": {
                "connect": {
                    "id": user_id
                }
            },
            "expires_at": new_expires_at,
        }
    )
    
    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }


@router.get("/me", response_model=UserProfileResponse)
async def get_current_user_info(user=Depends(get_current_user)):
    """Получить профиль и статистику текущего пользователя."""

    # Количество подписок на RSS-источники
    subscriptions_count = await db.subscription.count(
        where={"user_id": user.id}
    )

    # Количество подписок на темы
    themes_count = await db.themesubscription.count(
        where={"user_id": user.id}
    )

    # Количество избранных статей
    favorites_count = await db.favorite.count(
        where={"user_id": user.id}
    )

    return {
        "id": user.id,
        "email": user.email,
        "createdAt": user.createdAt,
        "subscriptions_count": subscriptions_count,
        "themes_count": themes_count,
        "favorites_count": favorites_count
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    logout_data: LogoutRequest,
    user=Depends(get_current_user)
):
    """
    Выход с текущего устройства.
    Удаляет конкретный refresh-токен из БД.
    """
    # 1. Ищем refresh-токен в БД
    stored_token = await db.refreshtoken.find_unique(
        where={"token": logout_data.refresh_token}
    )
    
    # 2. Проверяем, что токен существует и принадлежит текущему пользователю
    if not stored_token or stored_token.user_id != user.id:
        # Возвращаем 204 даже если токен не найден (идемпотентность)
        # Это предотвращает утечку информации о существовании токенов
        return None
    
    # 3. Удаляем refresh-токен
    await db.refreshtoken.delete(where={"id": stored_token.id})
    
    return None