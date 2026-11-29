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


async def next_presence(socket, user_id: int) -> dict:
    while True:
        presence = (await next_event(socket, "presence.changed"))["presence"]
        if presence["user_id"] == user_id:
            return presence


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

    owner_id = room["owner_id"]
    async with open_socket(b) as socket_b, open_socket(a2) as socket_a2:
        online = asyncio.create_task(next_presence(socket_b, owner_id))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        await socket_a2.send(json.dumps({"type": "activity", "activity": {"idle_ms": 0}}))
        presence = await asyncio.wait_for(online, 3)
        latency = time.monotonic() - sent
        require(
            "B's socket got presence.changed online for A",
            presence == {"user_id": owner_id, "status": "online"},
            presence,
        )
        require("presence online within 2 s", latency < 2, latency)
        print(f"     presence online latency {latency:.3f} s")
        snapshot = expect("B reads the presence snapshot", b.call("GET", "/api/v1/presence/"), 200)
        require(
            "the snapshot lists A online",
            {"user_id": owner_id, "status": "online"} in snapshot,
            snapshot,
        )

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
        first_seq = message["seq"]
        messages_path = f"/api/v1/chats/{chat_id}/messages"

        quoted = asyncio.create_task(next_event(socket_b, "message.created"))
        await asyncio.sleep(0.2)
        reply_body = {
            "text": "smoke reply",
            "client_msg_id": str(uuid.uuid4()),
            "reply_to_seq": first_seq,
        }
        reply = expect(
            "A1 replies to the first message", a1.call("POST", messages_path, reply_body), 201
        )
        quote = (await asyncio.wait_for(quoted, 3))["message"]["reply_to"]
        require(
            "B's socket got the reply with the original's snippet",
            quote is not None
            and quote["seq"] == first_seq
            and quote["snippet"] == "smoke \U0001f44b",
            quote,
        )

        updated = asyncio.create_task(next_event(socket_b, "message.updated"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        edited = expect(
            "A1 edits the first message",
            a1.call("PATCH", f"{messages_path}/{first_seq}", {"text": "smoke edited"}),
            200,
        )
        require("the edit response carries edited_at", edited["edited_at"] is not None, edited)
        change = (await asyncio.wait_for(updated, 3))["message"]
        latency = time.monotonic() - sent
        require(
            "B's socket got message.updated with the new text and edited_at",
            change["seq"] == first_seq and change["text"] == "smoke edited" and change["edited_at"],
            change,
        )
        print(f"     edit latency {latency:.3f} s")

        typing = asyncio.create_task(next_event(socket_a2, "typing.started"))
        await asyncio.sleep(0.2)
        await socket_b.send(json.dumps({"type": "typing", "typing": {"chat_id": chat_id}}))
        signal = (await asyncio.wait_for(typing, 3))["typing"]
        require(
            "A2's socket got typing.started with B's username",
            signal["chat_id"] == chat_id and signal["username"] == name_b,
            signal,
        )

        unread_message = expect(
            "B posts a message",
            b.call(
                "POST",
                messages_path,
                {"text": "smoke unread", "client_msg_id": str(uuid.uuid4())},
            ),
            201,
        )
        read_seq = unread_message["seq"]
        listed = expect("A1 lists chats", a1.call("GET", "/api/v1/chats/"), 200)
        entry = next(item for item in listed if item["chat_id"] == chat_id)
        require("A's chat list counts the unread message", entry["unread_count"] >= 1, entry)
        cleared = asyncio.create_task(next_event(socket_a2, "read_state.updated"))
        await asyncio.sleep(0.2)
        read_frame = {"type": "read", "read": {"chat_id": chat_id, "seq": read_seq}}
        await socket_a2.send(json.dumps(read_frame))
        read_state = (await asyncio.wait_for(cleared, 2))["read_state"]
        require(
            "A2's socket got read_state.updated with unread_count 0",
            read_state == {"chat_id": chat_id, "last_read_seq": read_seq, "unread_count": 0},
            read_state,
        )
        listed = expect("A1 lists chats again", a1.call("GET", "/api/v1/chats/"), 200)
        entry = next(item for item in listed if item["chat_id"] == chat_id)
        require(
            "A's chat list shows the cleared count",
            entry["unread_count"] == 0 and entry["last_read_seq"] == read_seq,
            entry,
        )

        removed = asyncio.create_task(next_event(socket_b, "message.deleted"))
        await asyncio.sleep(0.2)
        expect(
            "A1 deletes the first message", a1.call("DELETE", f"{messages_path}/{first_seq}"), 204
        )
        gone = (await asyncio.wait_for(removed, 3))["message"]
        require(
            "B's socket got message.deleted with the message ref",
            gone == {"chat_id": chat_id, "seq": first_seq, "author_id": owner_id},
            gone,
        )
        history = expect("A1 reads history", a1.call("GET", messages_path), 200)["items"]
        kept = next(item for item in history if item["seq"] == reply["seq"])
        require(
            "the reply lost its quote but kept reply_to_seq",
            kept["reply_to"] is None and kept["reply_to_seq"] == first_seq,
            kept,
        )

        sessions = expect("A1 lists sessions", a1.call("GET", "/api/v1/sessions/"), 200)["items"]
        other = [item for item in sessions if not item["is_current"]]
        require("A has one other session", len(other) == 1, sessions)
        offline = asyncio.create_task(next_presence(socket_b, owner_id))
        sent = time.monotonic()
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
        presence = await asyncio.wait_for(offline, 3)
        latency = time.monotonic() - sent
        require(
            "B's socket got presence.changed offline for A",
            presence == {"user_id": owner_id, "status": "offline"},
            presence,
        )
        require("presence offline within 2 s", latency < 2, latency)
        print(f"     presence offline latency {latency:.3f} s")

    try:
        async with open_socket(a1, origin="http://evil.test"):
            sys.exit("FAIL foreign Origin was accepted")
    except InvalidStatus as refused:
        require("foreign Origin refused", refused.response.status_code == 403, refused.response)

    mod = expect(
        "A1 creates a public room to moderate",
        a1.call("POST", "/api/v1/rooms/", {"name": f"mod-{RUN}", "visibility": "public"}),
        201,
    )
    mod_id = mod["chat_id"]
    expect("B joins the moderated room", b.call("POST", f"/api/v1/rooms/{mod_id}/join"), 201)
    b_id = expect("B reads its profile", b.call("GET", "/api/v1/users/me"), 200)["id"]
    mod_messages = f"/api/v1/chats/{mod_id}/messages"

    async with open_socket(b) as socket_b:
        revoked = asyncio.create_task(next_event(socket_b, "membership.revoked"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect(
            "A1 bans B",
            a1.call("DELETE", f"/api/v1/rooms/{mod_id}/members/{b_id}?cause=banned"),
            204,
        )
        event = await asyncio.wait_for(revoked, 3)
        latency = time.monotonic() - sent
        require(
            "B's socket got membership.revoked with cause banned",
            event["membership"] == {"chat_id": mod_id, "cause": "banned"},
            event,
        )
        require("ban reached the socket within 3 s", latency < 3, latency)
        print(f"     ban latency {latency:.3f} s")
        expect("B's history request is refused", b.call("GET", mod_messages), 403)
        refused = expect("B's join is refused", b.call("POST", f"/api/v1/rooms/{mod_id}/join"), 403)
        require(
            "the refusal names the ban",
            refused["detail"] == "You are banned from this room",
            refused,
        )

        bans = expect("A1 lists the bans", a1.call("GET", f"/api/v1/rooms/{mod_id}/bans"), 200)
        require(
            "the ban list shows B banned by A",
            len(bans["items"]) == 1
            and bans["items"][0]["user"]["username"] == name_b
            and bans["items"][0]["banned_by_user"]["username"] == name_a,
            bans,
        )
        expect("A1 unbans B", a1.call("DELETE", f"/api/v1/rooms/{mod_id}/bans/{b_id}"), 204)
        expect("B joins again", b.call("POST", f"/api/v1/rooms/{mod_id}/join"), 201)

        deleted = asyncio.create_task(next_event(socket_b, "membership.revoked"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect("A1 deletes the room", a1.call("DELETE", f"/api/v1/rooms/{mod_id}"), 204)
        event = await asyncio.wait_for(deleted, 3)
        latency = time.monotonic() - sent
        require(
            "B's socket got membership.revoked with cause deleted",
            event["membership"] == {"chat_id": mod_id, "cause": "deleted"},
            event,
        )
        require("delete reached the socket within 3 s", latency < 3, latency)
        print(f"     delete latency {latency:.3f} s")
        expect("B's history request answers 404", b.call("GET", mod_messages), 404)

    async with open_socket(b) as socket_b, open_socket(a1) as socket_a:
        requested = asyncio.create_task(next_event(socket_b, "friend_request.created"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        request = expect(
            "A1 sends B a friend request",
            a1.call("POST", "/api/v1/friend-requests/", {"username": name_b, "text": "hi"}),
            201,
        )
        arrived = (await asyncio.wait_for(requested, 3))["friend_request"]
        latency = time.monotonic() - sent
        require(
            "B's socket got friend_request.created with the text",
            arrived["id"] == request["id"] and arrived["text"] == "hi",
            arrived,
        )
        print(f"     friend request latency {latency:.3f} s")
        inbox = expect("B lists friend requests", b.call("GET", "/api/v1/friend-requests/"), 200)
        require("B sees the request", [item["id"] for item in inbox] == [request["id"]], inbox)

        befriended = asyncio.create_task(next_event(socket_a, "friendship.created"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect(
            "B accepts",
            b.call("POST", f"/api/v1/friend-requests/{request['id']}/accept"),
            204,
        )
        friendship = (await asyncio.wait_for(befriended, 3))["friendship"]
        latency = time.monotonic() - sent
        require(
            "A's socket got friendship.created with B as partner",
            friendship["partner"]["username"] == name_b,
            friendship,
        )
        print(f"     friendship latency {latency:.3f} s")
        chats = expect("B lists chats", b.call("GET", "/api/v1/chats/"), 200)
        dialog = next(item for item in chats if item["kind"] == "dm")
        dialog_id = dialog["chat_id"]
        require(
            "the dialog is the friendship's chat and B can post",
            dialog_id == friendship["chat_id"] and dialog["can_post"],
            dialog,
        )
        dialog_messages = f"/api/v1/chats/{dialog_id}/messages"

        delivered = asyncio.create_task(next_event(socket_b, "message.created"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect(
            "A1 posts to the dialog",
            a1.call(
                "POST", dialog_messages, {"text": "dialog hi", "client_msg_id": str(uuid.uuid4())}
            ),
            201,
        )
        message = (await asyncio.wait_for(delivered, 3))["message"]
        latency = time.monotonic() - sent
        require(
            "B's socket got the dialog message",
            message["chat_id"] == dialog_id and message["text"] == "dialog hi",
            message,
        )
        print(f"     dialog delivery latency {latency:.3f} s")

        ended = asyncio.create_task(next_event(socket_b, "friendship.deleted"))
        await asyncio.sleep(0.2)
        sent = time.monotonic()
        expect(
            "A1 bans B as a user", a1.call("POST", "/api/v1/user-bans/", {"username": name_b}), 201
        )
        gone = (await asyncio.wait_for(ended, 3))["friendship"]
        latency = time.monotonic() - sent
        require(
            "B's socket got friendship.deleted with A as partner",
            gone == {"chat_id": dialog_id, "partner_id": owner_id},
            gone,
        )
        require("ban reached the friend within 3 s", latency < 3, latency)
        print(f"     friend ban latency {latency:.3f} s")
        seen = []
        try:
            async with asyncio.timeout(1):
                while True:
                    seen.append(json.loads(await socket_b.recv())["type"])
        except TimeoutError:
            pass
        require("B's socket got no user_ban.created", "user_ban.created" not in seen, seen)
        rejected = expect(
            "B's post to the dialog is refused",
            b.call("POST", dialog_messages, {"text": "late", "client_msg_id": str(uuid.uuid4())}),
            403,
        )
        require(
            "the refusal says read-only",
            rejected["detail"] == "This conversation is read-only",
            rejected,
        )

    print("WS SMOKE OK")


asyncio.run(main())
