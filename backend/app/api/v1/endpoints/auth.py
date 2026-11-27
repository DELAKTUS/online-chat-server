from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.schemas.user import User as UserSchema
from app.schemas.user import UserCreate
from app.services.auth import auth_service

router = APIRouter()


@router.post("/register", response_model=UserSchema, status_code=201)
async def register(obj_in: UserCreate, db: AsyncSession = Depends(get_db)):
    return await auth_service.register(db, obj_in=obj_in)
