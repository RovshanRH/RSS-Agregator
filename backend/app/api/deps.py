from fastapi import Depends, HTTPException, status, Query
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from app.core.security import verify_token
from app.db import db

# OAuth2 схема для Swagger UI
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/users/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Получает текущего авторизованного пользователя из access-токена."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = verify_token(token)
        user_id = payload.get("sub")
        token_type = payload.get("type")
        
        if not user_id or token_type != "access":
            raise credentials_exception
    except Exception:
        raise credentials_exception
    
    user = await db.user.find_unique(where={"id": user_id})
    if not user:
        raise credentials_exception
    
    return user


class PaginationParams:
    """Параметры пагинации."""
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Номер страницы"),
        size: int = Query(20, ge=1, le=100, description="Размер страницы")
    ):
        self.page = page
        self.size = size
        self.skip = (page - 1) * size