from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.core.config import settings
from app.models.user import User
from app.repositories.xmpp_archive import xmpp_archive_repository
from app.schemas.admin import (
    ConnectedClient,
    DomainTraffic,
    FederationTraffic,
    S2SDirection,
    S2SLink,
    XmppConnections,
)
from app.services.xmpp_client import XmppUnavailable, xmpp_client


class AdminService:
    def require_site_admin(self, user: User) -> None:
        if not policy.can_view_site_admin(user=user):
            raise HTTPException(status_code=403, detail="Only the site admin can open this page")

    async def connections(self, *, user: User) -> XmppConnections:
        self.require_site_admin(user)
        try:
            sessions = await xmpp_client.connected_users_info()
            incoming = await xmpp_client.incoming_s2s_number()
            outgoing = await xmpp_client.outgoing_s2s_number()
        except XmppUnavailable as error:
            raise HTTPException(status_code=503, detail="Jabber server unavailable") from error
        clients = sorted(
            (
                ConnectedClient(
                    jid=item["jid"].split("/", 1)[0],
                    resource=item["resource"],
                    ip=item["ip"].removeprefix("::ffff:"),
                    tls="tls" in item["connection"],
                    connected_seconds=item["uptime"],
                )
                for item in sessions
            ),
            key=lambda client: (client.jid, client.resource),
        )
        links = [
            S2SLink(
                remote_domain=settings.XMPP_PEER_DOMAIN,
                direction=S2SDirection.incoming,
                connections=incoming,
            ),
            S2SLink(
                remote_domain=settings.XMPP_PEER_DOMAIN,
                direction=S2SDirection.outgoing,
                connections=outgoing,
            ),
        ]
        return XmppConnections(clients=clients, links=links)

    async def federation_traffic(self, db: AsyncSession, *, user: User) -> FederationTraffic:
        self.require_site_admin(user)
        try:
            incoming = await xmpp_client.incoming_s2s_number()
            outgoing = await xmpp_client.outgoing_s2s_number()
        except XmppUnavailable as error:
            raise HTTPException(status_code=503, detail="Jabber server unavailable") from error
        rows = await xmpp_archive_repository.traffic_by_domain(db, vhost=settings.XMPP_DOMAIN)
        return FederationTraffic(
            domains=[DomainTraffic.model_validate(row) for row in rows],
            incoming_connections=incoming,
            outgoing_connections=outgoing,
        )


admin_service = AdminService()
