import logging

from fastapi import HTTPException
from pydantic import ValidationError
from slixmpp.stanza import Message
from slixmpp.stanza.error import Error

from app.core.config import settings
from app.db.base import SessionLocal
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.user import user_repository
from app.schemas.message import BridgedMessageCreate
from app.services.message import message_service

logger = logging.getLogger(__name__)

STRANGER_REFUSAL = "Messages from strangers are rejected"

# slixmpp 1.17 omits this RFC 6120 condition and silently drops it when set.
Error.conditions.add("policy-violation")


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
    try:
        obj_in = BridgedMessageCreate(text=body)
    except ValidationError as exc:
        refuse(msg, "not-acceptable", exc.errors()[0]["msg"])
        return
    async with SessionLocal() as db:
        sender = await user_repository.get_by_username(db, username=msg["from"].user)
        recipient = await user_repository.get_by_username(db, username=msg["to"].user)
        if sender is None or recipient is None:
            refuse(msg, "service-unavailable", "Unknown user")
            return
        dialog = await dm_pair_repository.get(
            db, (min(sender.id, recipient.id), max(sender.id, recipient.id))
        )
        if dialog is None:
            refuse(msg, "policy-violation", STRANGER_REFUSAL)
            return
        try:
            await message_service.send(db, chat_id=dialog.chat_id, obj_in=obj_in, user=sender)
        except HTTPException as exc:
            if exc.status_code == 403:
                refuse(msg, "policy-violation", STRANGER_REFUSAL)
            elif exc.status_code == 422:
                refuse(msg, "not-acceptable", str(exc.detail))
            else:
                logger.warning("Bridged message failed: %s %s", exc.status_code, exc.detail)
                refuse(msg, "internal-server-error", "The message could not be delivered")
        except Exception:
            logger.exception("Bridged message failed")
            refuse(msg, "internal-server-error", "The message could not be delivered")
