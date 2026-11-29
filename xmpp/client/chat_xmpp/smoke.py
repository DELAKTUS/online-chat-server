import asyncio
import email.message
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request

from slixmpp.exceptions import IqError
from slixmpp.jid import JID
from slixmpp.stanza import Message

from chat_xmpp.client import (
    WEB_URL,
    XMPP_DOMAIN,
    XMPP_MUC_DOMAIN,
    AuthRefused,
    Session,
    connect_session,
)

BASE = WEB_URL.rstrip("/")
RUN = int(time.time())
NEGATIVE_WAIT_SECONDS = 3
USERNAME = f"x{RUN}a"
EMAIL = f"{USERNAME}@chat.local"
PASSWORD, CHANGED = "xmpp-pass-a1", "xmpp-pass-a2"
STRANGER = f"x{RUN}b"
STRANGER_PASSWORD = "xmpp-pass-b1"
REFUSAL = "Messages from strangers are rejected"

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
    leaked = await recipient.wait(lambda s: s["from"].bare == sender, NEGATIVE_WAIT_SECONDS)
    require(step, leaked is None, leaked)


async def bounced(step: str, sender: Session) -> None:
    error = await sender.wait(lambda s: isinstance(s, Message) and s["type"] == "error", 5)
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
        await b.client.plugin["xep_0030"].get_info(jid=a.client.boundjid, local=False, timeout=5)
        iq_error = None
    except IqError as error:
        iq_error = error
    require(
        "stranger e: IQ answered service-unavailable",
        iq_error is not None and "service-unavailable" in str(iq_error.iq["error"]),
        iq_error,
    )
    await silent("stranger e: IQ not delivered", a, b_bare)

    b.client.plugin["xep_0249"].send_invitation(a.client.boundjid, JID(f"room@{XMPP_MUC_DOMAIN}"))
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
    arrived = await a.wait(lambda s: isinstance(s, Message) and s["body"] == "same-account", 5)
    require("same account: own resources still reach each other", arrived is not None, None)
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
    roster = await a.client.get_roster()
    listed = {str(jid) for jid in roster["roster"]["items"]}
    require("stranger j: roster unchanged", b_bare not in listed, listed)

    await a.close()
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
    require("only PLAIN is offered after STARTTLS", mechanisms == {"PLAIN"}, sorted(mechanisms))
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
    await (await accepted("new password accepted after the web change", USERNAME, CHANGED)).close()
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

    print("XMPP SMOKE OK")


if __name__ == "__main__":
    asyncio.run(main())
