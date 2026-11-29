from fastapi import APIRouter, Depends

from app.api.dependencies import current_user
from app.models.user import User
from app.schemas.admin import XmppConnections
from app.services.admin import admin_service

router = APIRouter()


@router.get("/xmpp/connections", response_model=XmppConnections)
async def xmpp_connections(user: User = Depends(current_user)):
    return await admin_service.connections(user=user)
