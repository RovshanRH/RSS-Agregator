import asyncio
import hashlib
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from jose import JWTError
from prisma.errors import UniqueViolationError
from pydantic import BaseModel, EmailStr, Field

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
    verify_token,
)
from app.db import db

router = APIRouter()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    name: str | None = Field(None, min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _ensure_email_configured():
    if not settings.SMTP_HOST or not settings.EMAIL_FROM:
        raise HTTPException(
            status_code=503,
            detail="Email delivery is not configured",
        )


def _send_email(recipient: str, subject: str, body: str):
    _ensure_email_configured()
    message = EmailMessage()
    message["From"] = settings.EMAIL_FROM
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST, settings.SMTP_PORT, timeout=15
        ) as smtp:
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
            smtp.send_message(message)
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
            smtp.send_message(message)


async def _issue_security_token(user, purpose: str):
    _ensure_email_configured()
    token = secrets.token_urlsafe(32)
    await db.securitytoken.create(
        data={
            "token_hash": _token_hash(token),
            "purpose": purpose,
            "user_id": user.id,
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
        }
    )
    if purpose == "password_reset":
        url = f"{settings.APP_BASE_URL}/reset-password?token={token}"
        subject = "Сброс пароля"
    else:
        url = f"{settings.APP_BASE_URL}/verify-email?token={token}"
        subject = "Подтверждение email"
    try:
        await asyncio.to_thread(
            _send_email,
            user.email,
            subject,
            f"Перейдите по ссылке для завершения операции:\n{url}",
        )
    except (HTTPException, OSError, smtplib.SMTPException):
        await db.securitytoken.delete(where={"token_hash": _token_hash(token)})
        raise


async def _create_user(data: RegisterRequest):
    try:
        user = await db.user.create(
            data={
                "email": data.email,
                "name": data.name,
                "hashed_password": get_password_hash(data.password),
            }
        )
    except UniqueViolationError as exc:
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    return {"message": "User registered successfully", "user_id": user.id}


async def _login(email: str, password: str, request: Request):
    user = await db.user.find_unique(where={"email": email})
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.user_id = user.id
    access_token = create_access_token(data={"sub": user.id})
    refresh_token = create_refresh_token(data={"sub": user.id})
    await db.refreshtoken.create(
        data={
            "token": refresh_token,
            "user_id": user.id,
            "device_info": request.headers.get("user-agent"),
            "ip_address": request.client.host if request.client else None,
            "expires_at": datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        }
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest):
    return await _create_user(data)


@router.post("/login")
async def login(data: LoginRequest, request: Request):
    return await _login(data.email, data.password, request)


@router.delete("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(user=Depends(get_current_user)):
    await db.refreshtoken.delete_many(where={"user_id": user.id})


async def _refresh_tokens(token_data: RefreshRequest):
    try:
        payload = verify_token(token_data.refresh_token)
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from exc
    user_id = payload.get("sub")
    if not user_id or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    stored = await db.refreshtoken.find_unique(
        where={"token": token_data.refresh_token}
    )
    if not stored or stored.user_id != user_id:
        raise HTTPException(status_code=401, detail="Refresh token not found")
    if stored.expires_at < datetime.now(timezone.utc):
        await db.refreshtoken.delete(where={"id": stored.id})
        raise HTTPException(status_code=401, detail="Refresh token expired")
    await db.refreshtoken.delete(where={"id": stored.id})
    access_token = create_access_token(data={"sub": user_id})
    refresh_token = create_refresh_token(data={"sub": user_id})
    await db.refreshtoken.create(
        data={
            "token": refresh_token,
            "user_id": user_id,
            "expires_at": datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        }
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/refresh")
async def refresh_tokens(token_data: RefreshRequest):
    return await _refresh_tokens(token_data)


@router.get("/forgot-password")
async def forgot_password(email: EmailStr = Query(...)):
    _ensure_email_configured()
    user = await db.user.find_unique(where={"email": email})
    if user:
        await _issue_security_token(user, "password_reset")
    return {"message": "If the account exists, password reset instructions were sent"}


@router.post("/reset-password")
async def reset_password(data: ResetPasswordRequest):
    token_hash = _token_hash(data.token)
    stored = await db.securitytoken.find_unique(where={"token_hash": token_hash})
    now = datetime.now(timezone.utc)
    if not stored or stored.purpose != "password_reset" or stored.expires_at < now:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    await db.user.update(
        where={"id": stored.user_id},
        data={"hashed_password": get_password_hash(data.new_password)},
    )
    await db.securitytoken.delete(where={"id": stored.id})
    await db.refreshtoken.delete_many(where={"user_id": stored.user_id})
    return {"message": "Password has been reset"}


@router.post("/verify-email")
async def verify_email(data: VerifyEmailRequest):
    stored = await db.securitytoken.find_unique(
        where={"token_hash": _token_hash(data.token)}
    )
    if (
        not stored
        or stored.purpose != "email_verification"
        or stored.expires_at < datetime.now(timezone.utc)
    ):
        raise HTTPException(
            status_code=400, detail="Invalid or expired verification token"
        )
    await db.user.update(
        where={"id": stored.user_id},
        data={"is_verified": True},
    )
    await db.securitytoken.delete(where={"id": stored.id})
    return {"message": "Email verified"}


@router.post("/resend-verification")
async def resend_verification(data: ResendVerificationRequest):
    _ensure_email_configured()
    user = await db.user.find_unique(where={"email": data.email})
    if user and not user.is_verified:
        await _issue_security_token(user, "email_verification")
    return {"message": "If verification is needed, instructions were sent"}


@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    user=Depends(get_current_user),
):
    if not verify_password(data.old_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Old password is incorrect")
    await db.user.update(
        where={"id": user.id},
        data={"hashed_password": get_password_hash(data.new_password)},
    )
    await db.refreshtoken.delete_many(where={"user_id": user.id})
    return {"message": "Password has been changed"}
