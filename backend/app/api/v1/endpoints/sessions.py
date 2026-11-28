from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_session, current_user
from app.db.base import get_db
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.pagination import PaginatedResponse
from app.schemas.session import Session as SessionSchema
from app.services.session import session_service

router = APIRouter()


@router.get("/", response_model=PaginatedResponse[SessionSchema])
async def list_my_sessions(
    skip: int = Query(0, ge=0, le=2147483647),
    limit: int = Query(100, ge=1, le=100),
    session: UserSession = Depends(current_session),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await session_service.list_for_user(db, user_id=user.id, skip=skip, limit=limit)
    items = []
    for row in rows:
        item = SessionSchema.model_validate(row)
        item.is_current = row.id == session.id
        items.append(item)
    pages = (total + limit - 1) // limit if total else 1
    return PaginatedResponse(
        items=items, total=total, page=skip // limit + 1, size=len(items), pages=pages
    )


@router.delete("/{session_id}", status_code=204, response_model=None)
async def delete_my_session(
    session_id: RowId,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await session_service.end_session(db, session_id=session_id, user_id=user.id)
