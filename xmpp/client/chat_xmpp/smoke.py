import asyncio
import email.message
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET

from slixmpp.exceptions import IqError
from slixmpp.jid import JID
from slixmpp.stanza import Message, Presence

from chat_xmpp.client import (
    WEB_URL,
    XMPP_DOMAIN,
    XMPP_MUC_DOMAIN,
    XMPP_PEER_CA_FILE,
    XMPP_PEER_DOMAIN,
    AuthRefused,
    Session,
    connect_session,
    register_peer_account,
)

BASE = WEB_URL.rstrip("/")
RUN = int(time.time())
NEGATIVE_WAIT_SECONDS = 3
USERNAME = f"x{RUN}a"
EMAIL = f"{USERNAME}@chat.local"
PASSWORD, CHANGED = "xmpp-pass-a1", "xmpp-pass-a2"
STRANGER = f"x{RUN}b"
STRANGER_PASSWORD = "xmpp-pass-b1"
PEER = f"x{RUN}p"
PEER_PASSWORD = "xmpp-pass-p1"
REFUSAL = "Messages from strangers are rejected"
GATEWAY_DOMAIN = f"gw.{XMPP_DOMAIN}"

Reply = tuple[int, email.message.Message, str]


class Browser:
    def __init__(self) -> None:
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def call(self, method: str, path: str, body: object = None) -> Reply:
        request = urllib.request.Request(
            BASE + path,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request) as response:
                return response.status, response.headers, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read().decode()


def expect(step: str, reply: Reply, status: int, contains: str = "") -> Reply:
    code, _, body = reply
    if code != status or contains not in body:
        sys.exit(f"FAIL {step}: expected {status} {contains!r}, got {code} {body}")
    print(f"ok   {step}")
    return reply


def require(step: str, condition: bool, detail: object) -> None:
    if not condition:
        sys.exit(f"FAIL {step}: {detail}")
    print(f"ok   {step}")


async def refused(step: str, username: str, password: str) -> None:
    try:
        session = await connect_session(f"{username}@{XMPP_DOMAIN}", password)
    except AuthRefused:
        print(f"ok   {step}")
        return
    await session.close()
    sys.exit(f"FAIL {step}: login accepted")


async def accepted(step: str, username: str, password: str) -> Session:
    try:
        session = await connect_session(f"{username}@{XMPP_DOMAIN}", password)
    except AuthRefused:
        sys.exit(f"FAIL {step}: login refused")
    print(f"ok   {step}")
    return session


async def silent(step: str, recipient: Session, sender: str) -> None:
    leaked = await recipient.wait(
        lambda s: s["from"].bare == sender, NEGATIVE_WAIT_SECONDS
    )
    require(step, leaked is None, leaked)


async def bounced(step: str, sender: Session) -> None:
    error = await sender.wait(
        lambda s: isinstance(s, Message) and s["type"] == "error", 5
    )
    text = "" if error is None else str(error["error"])
    require(step, "policy-violation" in text and REFUSAL in text, text)


async def strangers() -> None:
    expect(
        "register stranger",
        Browser().call(
            "POST",
            "/api/v1/auth/register",
            {
                "email": f"{STRANGER}@chat.local",
                "username": STRANGER,
                "password": STRANGER_PASSWORD,
            },
        ),
        201,
    )
    a = await accepted("recipient signs in", USERNAME, PASSWORD)
    b = await accepted("stranger signs in", STRANGER, STRANGER_PASSWORD)
    a_bare, a_full = a.client.boundjid.bare, a.client.boundjid.full
    b_bare = b.client.boundjid.bare

    b.messages.clear()
    b.client.send_message(mto=a_bare, mbody="stranger-a", mtype="chat")
    await silent("stranger a: message not delivered", a, b_bare)
    await bounced("stranger a: sender gets policy-violation", b)

    typing = b.client.make_message(mto=a_bare, mtype="chat")
    typing["chat_state"] = "composing"
    typing.send()
    await silent("stranger b: typing not delivered", a, b_bare)

    b.client.send_presence(pto=a_bare)
    await silent("stranger c: directed presence not delivered", a, b_bare)

    b.client.send_presence(pto=a_bare, ptype="subscribe")
    await silent("stranger d: subscribe not delivered", a, b_bare)

    try:
        await b.client.plugin["xep_0030"].get_info(
            jid=a.client.boundjid, local=False, timeout=5
        )
        iq_error = None
    except IqError as error:
        iq_error = error
    require(
        "stranger e: IQ answered service-unavailable",
        iq_error is not None and "service-unavailable" in str(iq_error.iq["error"]),
        iq_error,
    )
    await silent("stranger e: IQ not delivered", a, b_bare)

    b.client.plugin["xep_0249"].send_invitation(
        a.client.boundjid, JID(f"room@{XMPP_MUC_DOMAIN}")
    )
    await silent("stranger f: invitation not delivered", a, b_bare)

    a.client.send_presence(pto=b_bare)
    b.client.send_message(mto=a_bare, mbody="stranger-g", mtype="chat")
    await silent("stranger g: message after directed presence not delivered", a, b_bare)

    b.client.send_message(mto=a_full, mbody="stranger-k", mtype="headline")
    await silent("stranger k: headline not delivered", a, b_bare)

    forged_presence = b.client.make_presence(pto=a_bare, ptype="error")
    forged_presence["error"]["condition"] = "forbidden"
    forged_presence["error"]["text"] = "forged presence error"
    forged_presence.send()
    forged_message = b.client.make_message(mto=a_full, mtype="error")
    forged_message["error"]["condition"] = "forbidden"
    forged_message["error"]["text"] = "forged message error"
    forged_message.send()
    await silent("stranger h: forged errors not delivered", a, b_bare)

    second = await accepted("same account second resource", USERNAME, PASSWORD)
    second.client.send_message(mto=a_full, mbody="same-account", mtype="chat")
    arrived = await a.wait(
        lambda s: isinstance(s, Message) and s["body"] == "same-account", 5
    )
    require(
        "same account: own resources still reach each other", arrived is not None, None
    )
    await second.close()

    await a.close()
    b.messages.clear()
    b.client.send_message(mto=a_bare, mbody="stranger-i", mtype="chat")
    await bounced("stranger i: offline message refused", b)
    a = await accepted("recipient signs in again", USERNAME, PASSWORD)
    await silent("stranger i: offline message not stored", a, b_bare)

    try:
        await a.client.update_roster(b_bare, name="stranger")
        roster_error = None
    except IqError as error:
        roster_error = error
    require(
        "stranger j: roster set answered not-allowed",
        roster_error is not None and "not-allowed" in str(roster_error.iq["error"]),
        roster_error,
    )
    await a.close()
    a = await accepted("recipient signs in for the roster check", USERNAME, PASSWORD)
    listed = await roster_subscriptions(a)
    require("stranger j: roster unchanged", b_bare not in listed, listed)

    await a.close()
    await b.close()


async def roster_subscriptions(session: Session) -> dict[str, str]:
    await session.client.get_roster()
    roster = session.client.client_roster
    return {str(jid): roster[jid]["subscription"] for jid in roster}


async def friends(web: Browser) -> None:
    sent = expect(
        "friend request sent",
        web.call("POST", "/api/v1/friend-requests/", {"username": STRANGER}),
        201,
    )
    friend_web = Browser()
    expect(
        "friend web sign in",
        friend_web.call(
            "POST",
            "/api/v1/auth/login",
            {
                "email": f"{STRANGER}@chat.local",
                "password": STRANGER_PASSWORD,
                "keep_signed_in": False,
            },
        ),
        200,
    )
    expect(
        "friend request accepted",
        friend_web.call(
            "POST", f"/api/v1/friend-requests/{json.loads(sent[2])['id']}/accept"
        ),
        204,
    )

    a = await accepted("friend a signs in", USERNAME, PASSWORD)
    b = await accepted("friend b signs in", STRANGER, STRANGER_PASSWORD)
    a_bare, b_bare = a.client.boundjid.bare, b.client.boundjid.bare

    seen_by_a = await a.wait(
        lambda s: (
            isinstance(s, Presence)
            and s["from"].bare == b_bare
            and s["type"] == "available"
        ),
        5,
    )
    require("friends: a sees b available", seen_by_a is not None, None)
    seen_by_b = await b.wait(
        lambda s: (
            isinstance(s, Presence)
            and s["from"].bare == a_bare
            and s["type"] == "available"
        ),
        5,
    )
    require("friends: b sees a available", seen_by_b is not None, None)

    a.client.send_message(mto=b_bare, mbody="friend-a", mtype="chat")
    delivered = await b.wait(
        lambda s: isinstance(s, Message) and s["body"] == "friend-a", 5
    )
    require("friends: a's message reaches b", delivered is not None, None)
    b.client.send_message(mto=a_bare, mbody="friend-b", mtype="chat")
    delivered = await a.wait(
        lambda s: isinstance(s, Message) and s["body"] == "friend-b", 5
    )
    require("friends: b's message reaches a", delivered is not None, None)

    typing = a.client.make_message(mto=b_bare, mtype="chat")
    typing["chat_state"] = "composing"
    typing.send()
    state = await b.wait(
        lambda s: (
            isinstance(s, Message)
            and s["from"].bare == a_bare
            and s["chat_state"] == "composing"
        ),
        5,
    )
    require("friends: chat state reaches b", state is not None, None)

    for name, session, contact in (("a", a, b_bare), ("b", b, a_bare)):
        listed = await roster_subscriptions(session)
        require(
            f"friends: {name} roster shows subscription both",
            listed.get(contact) == "both",
            listed,
        )

    a.client.send_presence(pto=b_bare, ptype="unsubscribe")
    a.client.send_presence(pto=b_bare, ptype="unsubscribed")
    await asyncio.sleep(NEGATIVE_WAIT_SECONDS)
    await a.close()
    await b.close()
    a = await accepted("friend a signs in after unsubscribe", USERNAME, PASSWORD)
    b = await accepted(
        "friend b signs in after unsubscribe", STRANGER, STRANGER_PASSWORD
    )
    for name, session, contact in (("a", a, b_bare), ("b", b, a_bare)):
        listed = await roster_subscriptions(session)
        require(
            f"friends: {name} roster still both after unsubscribe",
            listed.get(contact) == "both",
            listed,
        )

    await a.close()
    b.client.send_message(mto=a_bare, mbody="friend-offline", mtype="chat")
    await asyncio.sleep(1)
    a = await accepted("friend a signs in again", USERNAME, PASSWORD)
    stored = await a.wait(
        lambda s: isinstance(s, Message) and s["body"] == "friend-offline", 5
    )
    require(
        "friends: offline message arrives at the next login", stored is not None, None
    )

    await a.close()
    await b.close()


def drain(session: Session) -> None:
    session.messages.clear()
    session.presences.clear()
    session.iqs.clear()


async def traffic_blocked(label: str, sender: Session, recipient: Session) -> None:
    sender_bare, recipient_bare = (
        sender.client.boundjid.bare,
        recipient.client.boundjid.bare,
    )
    sender.client.send_message(mto=recipient_bare, mbody=f"{label}-text", mtype="chat")
    await silent(f"{label}: message not delivered", recipient, sender_bare)
    typing = sender.client.make_message(mto=recipient_bare, mtype="chat")
    typing["chat_state"] = "composing"
    typing.send()
    await silent(f"{label}: typing not delivered", recipient, sender_bare)
    sender.client.send_presence(pto=recipient_bare)
    await silent(f"{label}: directed presence not delivered", recipient, sender_bare)
    sender.client.send_presence(pto=recipient_bare, ptype="subscribe")
    await silent(f"{label}: subscribe not delivered", recipient, sender_bare)
    drain(sender)


async def bans(web: Browser) -> None:
    a = await accepted("ban: a signs in", USERNAME, PASSWORD)
    b = await accepted("ban: b signs in", STRANGER, STRANGER_PASSWORD)
    a_bare, b_bare, a_full = (
        a.client.boundjid.bare,
        b.client.boundjid.bare,
        a.client.boundjid.full,
    )
    learned = await b.wait(
        lambda s: isinstance(s, Presence) and s["from"].full == a_full, 5
    )
    require("ban: b learned a's full address while friends", learned is not None, None)

    expect(
        "ban: a bans b",
        web.call("POST", "/api/v1/user-bans/", {"username": STRANGER}),
        201,
    )
    await asyncio.sleep(1)
    drain(a)
    drain(b)

    await traffic_blocked("ban b to a", b, a)
    await traffic_blocked("ban a to b", a, b)

    forged_presence = b.client.make_presence(pto=a_bare, ptype="error")
    forged_presence["error"]["condition"] = "forbidden"
    forged_presence["error"]["text"] = "forged ban presence error"
    forged_presence.send()
    await silent("ban: forged error presence not delivered", a, b_bare)
    forged_message = b.client.make_message(mto=a_full, mtype="error")
    forged_message["error"]["condition"] = "forbidden"
    forged_message["error"]["text"] = "forged ban message error"
    forged_message.send()
    await silent("ban: forged error message not delivered", a, b_bare)

    await a.close()
    await b.close()
    a = await accepted("ban: a signs in again", USERNAME, PASSWORD)
    b = await accepted("ban: b signs in again", STRANGER, STRANGER_PASSWORD)
    for name, session, contact in (("a", a, b_bare), ("b", b, a_bare)):
        listed = await roster_subscriptions(session)
        require(
            f"ban: {name} roster no longer lists the other",
            contact not in listed,
            listed,
        )

    await a.close()
    await b.close()


def sign_in(username: str, password: str) -> Browser:
    web = Browser()
    expect(
        f"web sign in {username}",
        web.call(
            "POST",
            "/api/v1/auth/login",
            {
                "email": f"{username}@chat.local",
                "password": password,
                "keep_signed_in": False,
            },
        ),
        200,
    )
    return web


async def muc_rooms(session: Session) -> dict[str, str]:
    reply = await session.client.plugin["xep_0030"].get_items(
        jid=JID(XMPP_MUC_DOMAIN), local=False, timeout=5
    )
    return {str(jid): name or "" for jid, _, name in reply["disco_items"]["items"]}


async def join(session: Session, room: str, nick: str) -> Presence | None:
    session.client.plugin["xep_0045"].join_muc(JID(room), nick)
    return await session.wait(
        lambda s: (
            isinstance(s, Presence)
            and s["from"].full == f"{room}/{nick}"
            and s["type"] != "error"
        ),
        5,
    )


async def rooms(web: Browser) -> None:
    b_web = sign_in(STRANGER, STRANGER_PASSWORD)
    name = f"x{RUN}"
    created = expect(
        "muc: a creates a public room",
        web.call(
            "POST",
            "/api/v1/rooms/",
            {"name": name, "description": "Jabber smoke", "visibility": "public"},
        ),
        201,
    )
    chat_id = json.loads(created[2])["chat_id"]
    room = f"room-{chat_id}@{XMPP_MUC_DOMAIN}"

    a = await accepted("muc: a signs in", USERNAME, PASSWORD)
    b = await accepted("muc: b signs in", STRANGER, STRANGER_PASSWORD)
    a_bare, b_bare = a.client.boundjid.bare, b.client.boundjid.bare

    listing = await muc_rooms(a)
    require(
        "muc: disco lists the room under its web name",
        listing.get(room, "").startswith(name),
        listing,
    )

    require("muc: a joins the room", await join(a, room, USERNAME), None)
    require("muc: b joins the room", await join(b, room, STRANGER), None)
    for who, session, other_nick, other_bare in (
        ("a", a, STRANGER, b_bare),
        ("b", b, USERNAME, a_bare),
    ):
        seen = await session.wait(
            lambda s, nick=other_nick, bare=other_bare: (
                isinstance(s, Presence)
                and s["from"].full == f"{room}/{nick}"
                and s["muc"]["jid"].bare == bare
            ),
            5,
        )
        require(
            f"muc: {who} sees the other occupant's real JID", seen is not None, None
        )

    catalog = expect(
        "muc: catalog request",
        b_web.call("GET", f"/api/v1/rooms/?q={name}"),
        200,
    )
    entry = next(
        item for item in json.loads(catalog[2])["items"] if item["chat_id"] == chat_id
    )
    require(
        "muc: joining the MUC adds no web member",
        entry["member_count"] == 1 and not entry["is_member"],
        entry,
    )

    new_room = f"room-x{RUN}new@{XMPP_MUC_DOMAIN}"
    b.client.plugin["xep_0045"].join_muc(JID(new_room), STRANGER)
    refusal = await b.wait(
        lambda s: (
            isinstance(s, Presence)
            and s["from"].bare == new_room
            and s["type"] == "error"
        ),
        5,
    )
    require("muc: joining an unknown address is refused", refusal is not None, None)
    require("muc: no room was created", new_room not in await muc_rooms(a), None)

    renamed = f"x{RUN}r"
    expect(
        "muc: a renames the room",
        web.call(
            "PUT",
            f"/api/v1/rooms/{chat_id}",
            {"name": renamed, "description": "Jabber smoke", "visibility": "public"},
        ),
        200,
    )
    listing = await muc_rooms(a)
    require(
        "muc: disco shows the new web name",
        listing.get(room, "").startswith(renamed),
        listing,
    )

    expect(
        "muc: b joins the web room",
        b_web.call("POST", f"/api/v1/rooms/{chat_id}/join"),
        201,
    )
    a.messages.clear()
    b.messages.clear()
    b.client.plugin["xep_0045"].invite(JID(room), a_bare, "come in")
    rejected = await b.wait(
        lambda s: (
            isinstance(s, Message) and s["from"].bare == room and s["type"] == "error"
        ),
        5,
    )
    require(
        "muc: an occupant's invitation is refused with not-allowed",
        rejected is not None and "not-allowed" in str(rejected["error"]),
        rejected,
    )
    leaked = await a.wait(
        lambda s: isinstance(s, Message) and s["from"].bare == room,
        NEGATIVE_WAIT_SECONDS,
    )
    require("muc: the invitation never reaches the invitee", leaked is None, leaked)

    b_id = json.loads(
        expect("muc: b profile", b_web.call("GET", "/api/v1/users/me"), 200)[2]
    )["id"]
    expect(
        "muc: a bans b from the web room",
        web.call("DELETE", f"/api/v1/rooms/{chat_id}/members/{b_id}?cause=banned"),
        204,
    )
    removed = await b.wait(
        lambda s: (
            isinstance(s, Presence)
            and s["from"].full == f"{room}/{STRANGER}"
            and s["type"] == "unavailable"
        ),
        5,
    )
    require("muc: b is removed from the MUC at once", removed is not None, None)
    b.presences.clear()
    b.client.plugin["xep_0045"].join_muc(JID(room), STRANGER)
    barred = await b.wait(
        lambda s: (
            isinstance(s, Presence) and s["from"].bare == room and s["type"] == "error"
        ),
        5,
    )
    require(
        "muc: b's rejoin is refused",
        barred is not None and "forbidden" in str(barred["error"]),
        barred,
    )

    await a.close()
    await b.close()


async def error_from(
    step: str, session: Session, sender: str, condition: str
) -> None:
    error = await session.wait(
        lambda s: (
            isinstance(s, Message)
            and s["type"] == "error"
            and s["from"].bare == sender
        ),
        5,
    )
    require(step, error is not None and condition in str(error["error"]), error)


async def federation() -> None:
    register_peer_account(PEER, PEER_PASSWORD)
    print("ok   peer account on b.chat.test")
    a = await accepted("federation: a signs in on a.chat.test", USERNAME, PASSWORD)
    peer = await connect_session(
        f"{PEER}@{XMPP_PEER_DOMAIN}",
        PEER_PASSWORD,
        host=XMPP_PEER_DOMAIN,
        cafile=XMPP_PEER_CA_FILE,
    )
    print("ok   federation: peer signs in on b.chat.test")
    a_bare, peer_bare = a.client.boundjid.bare, peer.client.boundjid.bare

    a.client.send_message(mto=peer_bare, mbody="fed-a-to-b", mtype="chat")
    delivered = await peer.wait(
        lambda s: isinstance(s, Message) and s["body"] == "fed-a-to-b", 10
    )
    require("federation: a to b delivered", delivered is not None, None)
    peer.client.send_message(mto=a_bare, mbody="fed-b-to-a", mtype="chat")
    delivered = await a.wait(
        lambda s: isinstance(s, Message) and s["body"] == "fed-b-to-a", 10
    )
    require("federation: b to a delivered", delivered is not None, None)

    third = f"x{RUN}c@c.chat.test"
    a.client.send_message(mto=third, mbody="fed-a-to-c", mtype="chat")
    await error_from(
        "federation: a to a non-peer domain refused", a, third, "forbidden"
    )
    peer.client.send_message(mto=third, mbody="fed-b-to-c", mtype="chat")
    await error_from(
        "federation: b to a non-peer domain refused", peer, third, "forbidden"
    )

    iq = a.client.make_iq_set()
    iq.set_payload(ET.Element("{urn:xmpp:mam:2}prefs", default="never"))
    try:
        await iq.send(timeout=5)
        prefs_error = None
    except IqError as error:
        prefs_error = error
    require(
        "archive cannot be switched off",
        prefs_error is not None and "forbidden" in str(prefs_error.iq["error"]),
        prefs_error,
    )

    drain(a)
    drain(peer)
    peer_domain = JID(XMPP_PEER_DOMAIN)
    await a.client.plugin["xep_0191"].block(peer_domain)
    peer.client.send_message(mto=a_bare, mbody="fed-blocked", mtype="chat")
    await silent("federation: blocked domain delivers nothing", a, peer_bare)
    await error_from(
        "federation: blocked sender gets an error", peer, a_bare, "service-unavailable"
    )
    await a.client.plugin["xep_0191"].unblock(peer_domain)

    await a.close()
    await peer.close()


async def dialog_has(
    web: Browser, chat_id: int, text: str, author_id: int, seconds: float
) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        page = json.loads(web.call("GET", f"/api/v1/chats/{chat_id}/messages")[2])
        if any(
            m["text"] == text and m["author_id"] == author_id for m in page["items"]
        ):
            return True
        await asyncio.sleep(0.25)
    return False


async def bridge(web: Browser) -> None:
    b_web = sign_in(STRANGER, STRANGER_PASSWORD)
    b_id = json.loads(
        expect("bridge: b profile", b_web.call("GET", "/api/v1/users/me"), 200)[2]
    )["id"]
    expect(
        "bridge: a lifts the ban",
        web.call("DELETE", f"/api/v1/user-bans/{b_id}"),
        204,
    )
    sent = expect(
        "bridge: friend request sent",
        web.call("POST", "/api/v1/friend-requests/", {"username": STRANGER}),
        201,
    )
    expect(
        "bridge: friend request accepted",
        b_web.call(
            "POST", f"/api/v1/friend-requests/{json.loads(sent[2])['id']}/accept"
        ),
        204,
    )
    chats = json.loads(
        expect("bridge: a's chats", web.call("GET", "/api/v1/chats/"), 200)[2]
    )
    chat_id = next(chat["chat_id"] for chat in chats if chat["partner_id"] == b_id)

    b = await accepted("bridge: b signs in", STRANGER, STRANGER_PASSWORD)
    b.client.send_message(
        mto=f"{USERNAME}@{GATEWAY_DOMAIN}", mbody="bridge-in", mtype="chat"
    )
    require(
        "bridge: Jabber message appears in the web dialog",
        await dialog_has(web, chat_id, "bridge-in", b_id, 5),
        None,
    )

    expect(
        "bridge: web message sent",
        web.call(
            "POST",
            f"/api/v1/chats/{chat_id}/messages",
            {"text": "bridge-out", "client_msg_id": str(uuid.uuid4())},
        ),
        201,
    )
    delivered = await b.wait(
        lambda s: (
            isinstance(s, Message)
            and s["body"] == "bridge-out"
            and s["from"].bare == f"{USERNAME}@{GATEWAY_DOMAIN}"
        ),
        5,
    )
    require(
        "bridge: web message reaches b's Jabber client", delivered is not None, None
    )

    expect(
        "bridge: a ends the friendship",
        web.call("DELETE", f"/api/v1/friends/{b_id}"),
        204,
    )
    b.client.send_message(
        mto=f"{USERNAME}@{GATEWAY_DOMAIN}", mbody="bridge-refused", mtype="chat"
    )
    await bounced("bridge: a refused Jabber message gets policy-violation", b)
    require(
        "bridge: the refused message is not stored",
        not await dialog_has(web, chat_id, "bridge-refused", b_id, 1),
        None,
    )

    await b.close()


async def main() -> None:
    web = Browser()
    created = web.call(
        "POST",
        "/api/v1/auth/register",
        {"email": EMAIL, "username": USERNAME, "password": PASSWORD},
    )
    if created[0] == 429:
        sys.exit(
            "FAIL register: sign-up limit reached; run docker compose restart backend and retry"
        )
    expect("register", created, 201)

    await refused("wrong password refused", USERNAME, "wrong-password")
    await refused("unknown username refused", f"x{RUN}none", PASSWORD)
    session = await accepted("web password accepted over STARTTLS", USERNAME, PASSWORD)
    mechanisms = session.client.plugin["feature_mechanisms"].mech_list
    require(
        "only PLAIN is offered after STARTTLS",
        mechanisms == {"PLAIN"},
        sorted(mechanisms),
    )
    await session.close()

    expect(
        "web sign in",
        web.call(
            "POST",
            "/api/v1/auth/login",
            {"email": EMAIL, "password": PASSWORD, "keep_signed_in": False},
        ),
        200,
    )
    expect(
        "web password change",
        web.call(
            "POST",
            "/api/v1/users/me/password",
            {"current_password": PASSWORD, "new_password": CHANGED},
        ),
        204,
    )
    await refused("old password refused after the web change", USERNAME, PASSWORD)
    await (
        await accepted("new password accepted after the web change", USERNAME, CHANGED)
    ).close()
    expect(
        "web password change back",
        web.call(
            "POST",
            "/api/v1/users/me/password",
            {"current_password": CHANGED, "new_password": PASSWORD},
        ),
        204,
    )

    await strangers()
    await friends(web)
    await bans(web)
    await rooms(web)
    await federation()
    await bridge(web)

    print("XMPP SMOKE OK")


if __name__ == "__main__":
    asyncio.run(main())
