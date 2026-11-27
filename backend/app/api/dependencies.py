from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import get_db
from app.models.user import User
from app.models.user_session import UserSession
from app.services.session import session_service


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def current_session(request: Request, db: AsyncSession = Depends(get_db)) -> UserSession:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session = await session_service.resolve(db, token=token) if token else None
    if session is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return session


async def current_user(session: UserSession = Depends(current_session)) -> User:
    return session.user
