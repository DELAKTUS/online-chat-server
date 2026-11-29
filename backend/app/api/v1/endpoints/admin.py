from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.admin import FederationTraffic, XmppConnections
from app.services.admin import admin_service

router = APIRouter()


@router.get("/xmpp/connections", response_model=XmppConnections)
async def xmpp_connections(user: User = Depends(current_user)):
    return await admin_service.connections(user=user)


@router.get("/xmpp/federation", response_model=FederationTraffic)
async def xmpp_federation(
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.federation_traffic(db, user=user)
