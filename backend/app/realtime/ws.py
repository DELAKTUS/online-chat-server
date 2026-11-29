import asyncio
import logging
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app import policy
from app.core.config import settings
from app.db.base import SessionLocal
from app.realtime.hub import Connection, hub
from app.realtime.presence import presence
from app.schemas.events import (
    Activity,
    Read,
    TypingSignal,
    TypingStarted,
    client_message_adapter,
)
from app.services.chat import chat_service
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
    username = session.user.username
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
                presence.hidden[connection.user_id] = {
                    f"chat:{chat_id}"
                    for chat_id in await policy.frozen_dialog_ids(db, user_id=connection.user_id)
                }
        await websocket.accept()
        connection.writer = asyncio.create_task(connection.write_loop())
        presence.opened(connection)
        while (frame := await websocket.receive())["type"] != "websocket.disconnect":
            if frame.get("text") is None:
                continue
            try:
                message = client_message_adapter.validate_json(frame["text"])
            except ValidationError:
                logger.debug("Ignored client frame")
                continue
            if isinstance(message, Activity):
                presence.activity(connection, message.activity.idle_ms)
                continue
            if isinstance(message, Read):
                if f"chat:{message.read.chat_id}" in connection.topics:
                    read_failed = False
                    for attempt in range(2):
                        try:
                            async with SessionLocal() as db:
                                await chat_service.mark_read(
                                    db,
                                    user_id=connection.user_id,
                                    chat_id=message.read.chat_id,
                                    seq=message.read.seq,
                                )
                        except SQLAlchemyError:
                            if attempt == 0:
                                continue
                            logger.exception("Read cursor update failed; closing socket")
                            await websocket.close(code=1011)
                            read_failed = True
                        break
                    if read_failed:
                        break
                continue
            chat_id = message.typing.chat_id
            if f"chat:{chat_id}" not in connection.topics:
                continue
            now = time.monotonic()
            last = hub.typing_relayed.get((connection.user_id, chat_id))
            if last is not None and now - last < settings.TYPING_RELAY_INTERVAL_SECONDS:
                continue
            hub.typing_relayed[(connection.user_id, chat_id)] = now
            try:
                async with SessionLocal() as db:
                    if not await policy.can_post(db, user_id=connection.user_id, chat_id=chat_id):
                        continue
            except SQLAlchemyError:
                logger.warning("Typing eligibility check failed", exc_info=True)
                continue
            hub.publish(
                f"chat:{chat_id}",
                TypingStarted(
                    typing=TypingSignal(
                        chat_id=chat_id, user_id=connection.user_id, username=username
                    )
                ),
                exclude_user_id=connection.user_id,
                droppable=True,
            )
    finally:
        expiry.cancel()
        presence.closed(connection)
        hub.unregister(connection)
        if connection.writer:
            connection.writer.cancel()
