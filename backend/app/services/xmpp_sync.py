import asyncio
import logging
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.core.config import settings
from app.db.base import SessionLocal
from app.models.room import Room
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.services.xmpp_client import XmppUnavailable, xmpp_client

logger = logging.getLogger(__name__)

ROOM_PAGE_SIZE = 500


class XmppSyncService:
    async def local_roster_pairs(self, subs: str) -> set[tuple[str, str]]:
        suffix = f"@{xmpp_client.domain}"
        return {
            (user.removesuffix(suffix), contact.removesuffix(suffix))
            for user, contact in await xmpp_client.list_roster_items(subs)
            if user.endswith(suffix) and contact.endswith(suffix)
        }

    async def reconcile_rosters(self, db: AsyncSession) -> None:
        both = await self.local_roster_pairs("both")
        present = await self.local_roster_pairs("any")
        allowed: set[tuple[str, str]] = set()
        for first, second in await policy.messaging_username_pairs(db):
            allowed |= {(first, second), (second, first)}
        for user, contact in present - allowed:
            await xmpp_client.delete_roster_item(user, contact)
        for user, contact in allowed - both:
            await xmpp_client.add_roster_item(user, contact)

    async def reconcile_rooms(self, db: AsyncSession) -> None:
        room_jid = re.compile(rf"room-(\d+)@{re.escape(xmpp_client.muc_domain)}")
        mirrored = {
            int(match[1])
            for jid in await xmpp_client.online_rooms() or []
            if (match := room_jid.fullmatch(jid))
        }
        suffix = f"@{xmpp_client.domain}"
        live: dict[int, tuple[dict[str, str], set[str]]] = {}
        for chat_id in mirrored:
            live[chat_id] = (
                await xmpp_client.room_options(chat_id),
                {
                    entry["jid"].removesuffix(suffix)
                    for entry in await xmpp_client.room_affiliations(chat_id)
                    if entry["affiliation"] == "outcast" and entry["jid"].endswith(suffix)
                },
            )
        desired: dict[int, Room] = {}
        while True:
            page = await room_repository.list_public(
                db, q="", skip=len(desired), limit=ROOM_PAGE_SIZE
            )
            desired.update({room.chat_id: room for room in page})
            if len(page) < ROOM_PAGE_SIZE:
                break
        banned = await room_ban_repository.banned_usernames_by_room(db, chat_ids=list(desired))
        for chat_id in mirrored - desired.keys():
            await xmpp_client.destroy_room(chat_id)
        for chat_id, room in desired.items():
            outcasts: set[str] = set()
            if chat_id in mirrored:
                options, outcasts = live[chat_id]
                for option, value in (("title", room.name), ("description", room.description)):
                    if options[option] != value:
                        await xmpp_client.set_room_option(chat_id, option, value)
            else:
                await xmpp_client.create_room(
                    chat_id, title=room.name, description=room.description
                )
            wanted = banned.get(chat_id, set())
            for username in wanted - outcasts:
                await xmpp_client.set_affiliation(chat_id, username, "outcast")
            for username in outcasts - wanted:
                await xmpp_client.set_affiliation(chat_id, username, "none")

    async def reconcile(self, db: AsyncSession) -> None:
        await self.reconcile_rosters(db)
        await self.reconcile_rooms(db)

    async def run(self) -> None:
        while True:
            delay = settings.XMPP_RECONCILE_SECONDS
            try:
                async with SessionLocal() as db:
                    await self.reconcile(db)
            except XmppUnavailable:
                logger.warning("Jabber reconcile could not reach ejabberd", exc_info=True)
                delay = settings.XMPP_RECONCILE_RETRY_SECONDS
            except Exception:
                logger.exception("Jabber reconcile failed")
                delay = settings.XMPP_RECONCILE_RETRY_SECONDS
            await asyncio.sleep(delay)


xmpp_sync = XmppSyncService()
