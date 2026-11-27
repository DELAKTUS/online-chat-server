from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import get_db
from app.schemas.auth import LoginRequest
from app.schemas.user import User as UserSchema
from app.schemas.user import UserCreate
from app.services.auth import auth_service

router = APIRouter()


@router.post("/register", response_model=UserSchema, status_code=201)
async def register(obj_in: UserCreate, db: AsyncSession = Depends(get_db)):
    return await auth_service.register(db, obj_in=obj_in)


@router.post("/login", response_model=UserSchema)
async def login(
    obj_in: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user, token = await auth_service.login(
        db,
        obj_in=obj_in,
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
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
