import asyncio
import os
import ssl
from collections.abc import Callable

import slixmpp
from slixmpp.stanza import Message, Presence
from slixmpp.stanza.iq import Iq
from slixmpp.xmlstream.handler import Callback
from slixmpp.xmlstream.matcher import MatchXPath

XMPP_HOST = os.environ.get("XMPP_HOST", "a.chat.test")
XMPP_C2S_PORT = int(os.environ.get("XMPP_C2S_PORT", "5222"))
XMPP_DOMAIN = os.environ.get("XMPP_DOMAIN", "a.chat.test")
XMPP_MUC_DOMAIN = os.environ.get("XMPP_MUC_DOMAIN", "conference.a.chat.test")
XMPP_CA_FILE = os.environ.get("XMPP_CA_FILE", "/xmpp-data/tls/server.crt")
WEB_URL = os.environ.get("WEB_URL", "http://web")

CONNECT_SECONDS = 10

Stanza = Message | Presence | Iq


class AuthRefused(Exception):
    pass


class Session:
    def __init__(self, client: slixmpp.ClientXMPP) -> None:
        self.client = client
        self.messages: list[Message] = []
        self.presences: list[Presence] = []
        self.iqs: list[Iq] = []
        # Generic slixmpp events miss MUC presences, so every stanza is captured raw.
        for kind, received in (
            ("message", self.messages),
            ("presence", self.presences),
            ("iq", self.iqs),
        ):
            client.register_handler(
                Callback(f"all-{kind}", MatchXPath(f"{{jabber:client}}{kind}"), received.append)
            )

    async def wait(self, predicate: Callable[[Stanza], bool], seconds: float) -> Stanza | None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + seconds
        while loop.time() < deadline:
            for stanza in (*self.messages, *self.presences, *self.iqs):
                if predicate(stanza):
                    return stanza
            await asyncio.sleep(0.05)
        return None

    async def close(self) -> None:
        await self.client.disconnect()


async def connect_session(jid: str, password: str) -> Session:
    client = slixmpp.ClientXMPP(jid, password)
    for plugin in ("xep_0030", "xep_0045", "xep_0085", "xep_0249"):
        client.register_plugin(plugin)
    client.enable_direct_tls = False
    client.enable_plaintext = False
    client.ssl_context = ssl.create_default_context(cafile=XMPP_CA_FILE)
    session = Session(client)
    outcome: asyncio.Future[bool] = asyncio.get_running_loop().create_future()

    async def started(_: object) -> None:
        client.send_presence()
        await client.get_roster()
        if not outcome.done():
            outcome.set_result(True)

    def refused(_: object) -> None:
        if not outcome.done():
            outcome.set_result(False)

    client.add_event_handler("session_start", started)
    client.add_event_handler("failed_auth", refused)
    client.connect(XMPP_HOST, XMPP_C2S_PORT)
    try:
        accepted = await asyncio.wait_for(outcome, CONNECT_SECONDS)
    except TimeoutError:
        await session.close()
        raise
    if not accepted:
        await session.close()
        raise AuthRefused(jid)
    return session
