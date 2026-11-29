import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import get_db
from app.schemas.xmpp import XmppAuthRequest, XmppAuthResult
from app.services.auth import auth_service

router = APIRouter()


def require_xmpp_secret(x_xmpp_auth_secret: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_xmpp_auth_secret.encode(), settings.XMPP_AUTH_SECRET.encode()):
        raise HTTPException(status_code=403, detail="Forbidden")


@router.post("/auth", response_model=XmppAuthResult, dependencies=[Depends(require_xmpp_secret)])
async def xmpp_auth(obj_in: XmppAuthRequest, db: AsyncSession = Depends(get_db)):
    return XmppAuthResult(result=await auth_service.check_xmpp(db, obj_in=obj_in))
