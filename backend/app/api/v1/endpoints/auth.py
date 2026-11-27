from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import client_ip, current_session
from app.core.config import settings
from app.db.base import get_db
from app.models.user_session import UserSession
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequested,
)
from app.schemas.user import User as UserSchema
from app.schemas.user import UserCreate
from app.services.auth import auth_service
from app.services.session import session_service

router = APIRouter()


@router.post("/register", response_model=UserSchema, status_code=201)
async def register(
    obj_in: UserCreate,
    ip: str | None = Depends(client_ip),
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.register(db, obj_in=obj_in, ip=ip)


@router.post("/login", response_model=UserSchema)
async def login(
    obj_in: LoginRequest,
    request: Request,
    response: Response,
    ip: str | None = Depends(client_ip),
    db: AsyncSession = Depends(get_db),
):
    user, token = await auth_service.login(
        db,
        obj_in=obj_in,
        user_agent=request.headers.get("user-agent"),
        ip=ip,
    )
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        token,
        max_age=settings.SESSION_REMEMBER_DAYS * 86400 if obj_in.keep_signed_in else None,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
    )
    return user


@router.post("/logout", status_code=204, response_model=None)
async def logout(
    response: Response,
    session: UserSession = Depends(current_session),
    db: AsyncSession = Depends(get_db),
):
    await session_service.logout(db, session=session)
    response.delete_cookie(
        settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
    )


@router.post("/password-reset/request", status_code=202, response_model=PasswordResetRequested)
async def request_password_reset(
    obj_in: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    ip: str | None = Depends(client_ip),
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.request_password_reset(
        db, obj_in=obj_in, background_tasks=background_tasks, ip=ip
    )


@router.post("/password-reset/confirm", status_code=204, response_model=None)
async def confirm_password_reset(
    obj_in: PasswordResetConfirm,
    ip: str | None = Depends(client_ip),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.confirm_password_reset(db, obj_in=obj_in, ip=ip)
