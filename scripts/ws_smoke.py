import asyncio
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
import uuid

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.typing import Origin

BASE = "http://web"
RUN = int(time.time())
PASSWORD = "smoke-pass-1"
TEXT = "smoke \U0001f44b\nsecond line"

Reply = tuple[int, str]


class Browser:
    def __init__(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method: str, path: str, body: object = None) -> Reply:
        request = urllib.request.Request(
            BASE + path,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def cookie_header(self) -> str:
        return "; ".join(f"{cookie.name}={cookie.value}" for cookie in self.jar)


def expect(step: str, reply: Reply, status: int) -> dict:
    code, body = reply
    if code != status:
        sys.exit(f"FAIL {step}: expected {status}, got {code} {body}")
    print(f"ok   {step}")
    return json.loads(body) if body else {}


def require(step: str, condition: bool, detail: object) -> None:
    if not condition:
        sys.exit(f"FAIL {step}: {detail}")
    print(f"ok   {step}")


def open_socket(browser: Browser, origin: str = BASE):
    return connect(
        "ws://web/ws", origin=Origin(origin), additional_headers={"Cookie": browser.cookie_header()}
    )


async def next_event(socket, kind: str) -> dict:
    while True:
        event = json.loads(await socket.recv())
        if event["type"] == kind:
            return event


async def main() -> None:
    name_a, name_b = f"wsa{RUN}", f"wsb{RUN}"
    anonymous, a1, a2, b = Browser(), Browser(), Browser(), Browser()
    for name in (name_a, name_b):
        expect(
            f"register {name}",
            anonymous.call(
                "POST",
                "/api/v1/auth/register",
                {"email": f"{name}@chat.local", "username": name, "password": PASSWORD},
            ),
            201,
        )
    for step, browser, name in (("A1", a1, name_a), ("A2", a2, name_a), ("B", b, name_b)):
        credentials = {"email": f"{name}@chat.local", "password": PASSWORD}
        expect(f"sign in {step}", browser.call("POST", "/api/v1/auth/login", credentials), 200)

    room = expect(
        "A1 creates a public room",
        a1.call("POST", "/api/v1/rooms/", {"name": f"smoke-{RUN}", "visibility": "public"}),
        201,
    )
    chat_id = room["chat_id"]
    expect("B joins", b.call("POST", f"/api/v1/rooms/{chat_id}/join"), 201)

    async with open_socket(b) as socket_b, open_socket(a2) as socket_a2:
        client_msg_id = str(uuid.uuid4())
        delivered = asyncio.create_task(next_event(socket_b, "message.created"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect(
            "A1 posts a message",
            a1.call(
                "POST",
                f"/api/v1/chats/{chat_id}/messages",
                {"text": TEXT, "client_msg_id": client_msg_id},
            ),
            201,
        )
        event = await asyncio.wait_for(delivered, 3)
        latency = time.monotonic() - sent
        message = event["message"]
        require(
            "B's socket got message.created with the same text and client_msg_id",
            message["text"] == TEXT and message["client_msg_id"] == client_msg_id,
            message,
        )
        require("delivery within 3 s", latency < 3, latency)
        print(f"     delivery latency {latency:.3f} s")

        sessions = expect("A1 lists sessions", a1.call("GET", "/api/v1/sessions/"), 200)["items"]
        other = [item for item in sessions if not item["is_current"]]
        require("A has one other session", len(other) == 1, sessions)
        expect(
            "A1 logs out A2's session",
            a1.call("DELETE", f"/api/v1/sessions/{other[0]['id']}"),
            204,
        )
        try:
            while True:
                await asyncio.wait_for(socket_a2.recv(), 2)
        except ConnectionClosed as closed:
            require(
                "A2's socket closed with 4401",
                closed.rcvd is not None and closed.rcvd.code == 4401,
                closed.rcvd,
            )
        except TimeoutError:
            sys.exit("FAIL A2's socket stayed open")

    try:
        async with open_socket(a1, origin="http://evil.test"):
            sys.exit("FAIL foreign Origin was accepted")
    except InvalidStatus as refused:
        require("foreign Origin refused", refused.response.status_code == 403, refused.response)

    print("WS SMOKE OK")


asyncio.run(main())
