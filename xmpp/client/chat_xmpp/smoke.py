import asyncio
import email.message
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request

from chat_xmpp.client import WEB_URL, XMPP_DOMAIN, AuthRefused, Session, connect_session

BASE = WEB_URL.rstrip("/")
RUN = int(time.time())
NEGATIVE_WAIT_SECONDS = 3
USERNAME = f"x{RUN}a"
EMAIL = f"{USERNAME}@chat.local"
PASSWORD, CHANGED = "xmpp-pass-a1", "xmpp-pass-a2"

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

    print("XMPP SMOKE OK")


if __name__ == "__main__":
    asyncio.run(main())
