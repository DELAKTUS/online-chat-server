import asyncio
import logging
from collections.abc import Awaitable, Callable

import slixmpp
from slixmpp import JID
from slixmpp.stanza import Message

from app.core.config import settings

logger = logging.getLogger(__name__)


class GatewayComponent(slixmpp.ComponentXMPP):
    def __init__(self, on_message: Callable[[Message], Awaitable[None]]) -> None:
        super().__init__(settings.XMPP_GATEWAY_DOMAIN, settings.XMPP_GATEWAY_SECRET)
        self.stopping = False
        self.add_event_handler("message", on_message)
        self.add_event_handler("disconnected", self.reconnect_later)
        self.add_event_handler("connection_failed", self.reconnect_later)

    def connect_to_server(self) -> None:
        if not self.stopping:
            self.connect(settings.XMPP_GATEWAY_HOST, settings.XMPP_GATEWAY_PORT)

    def reconnect_later(self, _: object) -> None:
        if not self.stopping:
            logger.warning("Jabber gateway disconnected, reconnecting")
            asyncio.get_running_loop().call_later(
                settings.XMPP_GATEWAY_RETRY_SECONDS, self.connect_to_server
            )


class XmppBridge:
    def __init__(self) -> None:
        self.component: GatewayComponent | None = None

    def start(self, *, on_message: Callable[[Message], Awaitable[None]]) -> None:
        self.component = GatewayComponent(on_message)
        self.component.connect_to_server()

    async def send_dialog_message(self, *, author: str, partner: str, text: str) -> None:
        if self.component is None or not self.component.is_connected():
            logger.warning("Jabber gateway not connected, message from %s not bridged", author)
            return
        self.component.send_message(
            mto=JID(f"{partner}@{settings.XMPP_DOMAIN}"),
            mfrom=f"{author}@{settings.XMPP_GATEWAY_DOMAIN}",
            mbody=text,
            mtype="chat",
        )

    async def stop(self) -> None:
        if self.component is not None:
            self.component.stopping = True
            await self.component.disconnect()
            self.component = None


xmpp_bridge = XmppBridge()
