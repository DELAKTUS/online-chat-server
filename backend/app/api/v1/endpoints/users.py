from fastapi import APIRouter, Depends

from app.api.dependencies import current_user
from app.models.user import User
from app.schemas.user import User as UserSchema

router = APIRouter()


@router.get("/me", response_model=UserSchema)
async def read_me(user: User = Depends(current_user)):
    return user
