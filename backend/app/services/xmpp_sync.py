from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.services.xmpp_client import xmpp_client


class XmppSyncService:
    async def local_roster_pairs(self, subs: str) -> set[tuple[str, str]]:
        suffix = f"@{xmpp_client.domain}"
        return {
            (user.removesuffix(suffix), contact.removesuffix(suffix))
            for user, contact in await xmpp_client.list_roster_items(subs)
            if user.endswith(suffix) and contact.endswith(suffix)
        }

    async def reconcile_rosters(self, db: AsyncSession) -> None:
        allowed: set[tuple[str, str]] = set()
        for first, second in await policy.messaging_username_pairs(db):
            allowed |= {(first, second), (second, first)}
        both = await self.local_roster_pairs("both")
        present = await self.local_roster_pairs("any")
        for user, contact in allowed - both:
            await xmpp_client.add_roster_item(user, contact)
        for user, contact in present - allowed:
            await xmpp_client.delete_roster_item(user, contact)

    async def reconcile(self, db: AsyncSession) -> None:
        await self.reconcile_rosters(db)


xmpp_sync = XmppSyncService()
