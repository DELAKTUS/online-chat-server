import logging

from fastapi import HTTPException
from slixmpp.stanza import Message

from app.core.config import settings
from app.db.base import SessionLocal
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.user import user_repository
from app.schemas.message import BridgedMessageCreate
from app.services.message import message_service

logger = logging.getLogger(__name__)

STRANGER_REFUSAL = "Messages from strangers are rejected"


def refuse(msg: Message, condition: str, text: str) -> None:
    reply = msg.reply()
    reply["type"] = "error"
    reply["error"]["type"] = "cancel"
    reply["error"]["condition"] = condition
    reply["error"]["text"] = text
    reply.send()


async def deliver_jabber_message(msg: Message) -> None:
    body = msg["body"]
    if not body or msg["type"] not in ("chat", "normal"):
        return
    if msg["from"].domain != settings.XMPP_DOMAIN:
        refuse(msg, "service-unavailable", "Only users of this server can use the gateway")
        return
    async with SessionLocal() as db:
        sender = await user_repository.get_by_username(db, username=msg["from"].user)
        recipient = await user_repository.get_by_username(db, username=msg["to"].user)
        dialog = (
            await dm_pair_repository.get(
                db, (min(sender.id, recipient.id), max(sender.id, recipient.id))
            )
            if sender and recipient
            else None
        )
        if sender is None or dialog is None:
            refuse(msg, "policy-violation", STRANGER_REFUSAL)
            return
        try:
            await message_service.send(
                db, chat_id=dialog.chat_id, obj_in=BridgedMessageCreate(text=body), user=sender
            )
        except HTTPException:
            refuse(msg, "policy-violation", STRANGER_REFUSAL)
