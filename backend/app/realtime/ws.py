import asyncio
import logging
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket

from app import policy
from app.core.config import settings
from app.db.base import SessionLocal
from app.realtime.hub import Connection, hub
from app.services.session import session_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin is None or urlsplit(origin).netloc != websocket.headers.get("host"):
        await websocket.close()
        return
    token = websocket.cookies.get(settings.SESSION_COOKIE_NAME)
    async with SessionLocal() as db:
        session = await session_service.resolve(db, token=token) if token else None
    if session is None or token is None:
        await websocket.close()
        return
    connection = Connection(websocket, user_id=session.user_id, session_id=session.id)
    delay = max((session.expires_at - datetime.now(UTC)).total_seconds(), 0)
    expiry = asyncio.get_running_loop().call_later(delay, hub.close, connection, 4401)
    try:
        async with hub.user_locks[connection.user_id]:
            hub.register(connection)
            async with SessionLocal() as db:
                if await session_service.resolve(db, token=token) is None:
                    await websocket.close()
                    return
                for chat_id in await policy.readable_chat_ids(db, user_id=connection.user_id):
                    hub.subscribe(connection, f"chat:{chat_id}")
        await websocket.accept()
        connection.writer = asyncio.create_task(connection.write_loop())
        while (await websocket.receive())["type"] != "websocket.disconnect":
            logger.debug("Ignored client frame")
    finally:
        expiry.cancel()
        hub.unregister(connection)
        if connection.writer:
            connection.writer.cancel()
