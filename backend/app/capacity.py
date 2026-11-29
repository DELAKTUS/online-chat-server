import asyncio
import json
import logging
import math
import sys
import urllib.error
import urllib.request
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from time import perf_counter

import uvloop
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed
from websockets.typing import Origin

from app.core.config import settings
from app.db.base import SessionLocal
from app.repositories.user import user_repository
from app.schemas.friend_request import FriendRequestCreate
from app.schemas.room import RoomCreate, RoomVisibility
from app.services.auth import auth_service
from app.services.friend_request import friend_request_service
from app.services.room import room_service
from app.services.session import session_service

logger = logging.getLogger(__name__)

SMOKE = "--smoke" in sys.argv
USERS, CONNECTED, ROOMS, ROOMS_PER_USER, FRIEND_OFFSETS = (
    (5, 3, 2, 1, 1) if SMOKE else (1000, 300, 100, 19, 25)
)
WEB_HOST = "web"
BASE_URL = f"http://{WEB_HOST}"
WS_URL = f"ws://{WEB_HOST}/ws"
PASSWORD = "capacity-pass-1"
SETUP_CONCURRENCY = 8
HASH_CONCURRENCY = 4
SOCKET_OPEN_CONCURRENCY = 50
ACTIVITY_SECONDS = 5
DELIVERY_LIMIT_SECONDS = 3.0
BOOTSTRAP_PATHS = (
    "/api/v1/users/me",
    "/api/v1/chats/",
    "/api/v1/invitations/",
    "/api/v1/friend-requests/",
    "/api/v1/presence/",
)
# Blocking REST calls on the loop would distort every receive stamp.
POOL = ThreadPoolExecutor(max_workers=64)


@dataclass
class Client:
    token: str
    socket: ClientConnection


@dataclass
class Run:
    big_id: int
    clients: list[Client] = field(default_factory=list)
    members_of: defaultdict[int, list[Client]] = field(default_factory=lambda: defaultdict(list))
    sent: dict[str, tuple[float, int]] = field(default_factory=dict)
    received: defaultdict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    bootstrap: list[float] = field(default_factory=list)
    member_lists: list[float] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)


def username(n: int) -> str:
    return f"cap{n:04d}"


async def limited[T](limit: int, jobs: Iterable[Awaitable[T]]) -> list[T]:
    slots = asyncio.Semaphore(limit)

    async def guarded(job: Awaitable[T]) -> T:
        async with slots:
            return await job

    return await asyncio.gather(*(guarded(job) for job in jobs))


def timing(values: list[float]) -> str:
    ordered = sorted(values)
    if not ordered:
        return "no samples"
    p50 = ordered[max(math.ceil(len(ordered) * 0.5) - 1, 0)]
    return f"p50 {p50 * 1000:.0f} ms, max {ordered[-1] * 1000:.0f} ms"


async def create_user(n: int) -> None:
    async with SessionLocal() as db:
        await auth_service.create_user(
            db, email=f"{username(n)}@capacity.test", username=username(n), password=PASSWORD
        )
        await db.commit()


async def create_room(owner: int, name: str) -> int:
    async with SessionLocal() as db:
        user = await user_repository.get_by_username(db, username=username(owner))
        assert user is not None
        room = await room_service.create_room(
            db, obj_in=RoomCreate(name=name, visibility=RoomVisibility.public), user=user
        )
        return room.chat_id


async def join_room(n: int, chat_id: int) -> None:
    async with SessionLocal() as db:
        user = await user_repository.get_by_username(db, username=username(n))
        assert user is not None
        await room_service.join_room(db, chat_id=chat_id, user=user)


async def befriend(pair: tuple[int, int]) -> None:
    async with SessionLocal() as db:
        sender = await user_repository.get_by_username(db, username=username(pair[0]))
        recipient = await user_repository.get_by_username(db, username=username(pair[1]))
        assert sender is not None and recipient is not None
        request = await friend_request_service.send(
            db, sender=sender, obj_in=FriendRequestCreate(username=recipient.username)
        )
        await friend_request_service.accept(db, request_id=request.id, user=recipient)


async def issue_token(n: int) -> str:
    async with SessionLocal() as db:
        user = await user_repository.get_by_username(db, username=username(n))
        assert user is not None
        token = await auth_service.issue_session(
            db, user_id=user.id, user_agent="capacity-check", ip=None, keep_signed_in=False
        )
        await db.commit()
        return token


async def prepare() -> tuple[list[str], int]:
    await limited(HASH_CONCURRENCY, (create_user(n) for n in range(USERS)))
    big_id = await create_room(0, "big")
    room_ids = [await create_room(j, f"r{j:02d}") for j in range(ROOMS)]
    joins = [(n, big_id) for n in range(1, USERS)]
    for i in range(CONNECTED):
        for k in range(ROOMS_PER_USER):
            j = (i + 5 * k) % ROOMS
            if j != i:
                joins.append((i, room_ids[j]))
    await limited(SETUP_CONCURRENCY, (join_room(n, chat_id) for n, chat_id in joins))
    pairs = [
        (i, (i + d) % CONNECTED) for i in range(CONNECTED) for d in range(1, FRIEND_OFFSETS + 1)
    ]
    await limited(SETUP_CONCURRENCY, (befriend(pair) for pair in pairs))
    tokens = [await issue_token(n) for n in range(CONNECTED)]
    async with SessionLocal() as check:
        missing = [t for t in tokens if await session_service.resolve(check, token=t) is None]
    if missing:
        logger.error("CAPACITY FAIL setup: %d of %d sessions not visible", len(missing), CONNECTED)
        raise SystemExit(1)
    logger.info(
        "setup done: %d users, %d rooms, %d friendships, %d sessions",
        USERS,
        ROOMS + 1,
        len(pairs),
        CONNECTED,
    )
    return tokens, big_id


def http(method: str, path: str, token: str, body: object = None) -> tuple[int, bytes, float]:
    request = urllib.request.Request(
        BASE_URL + path,
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={
            "Content-Type": "application/json",
            "Cookie": f"{settings.SESSION_COOKIE_NAME}={token}",
        },
    )
    started = perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read(), perf_counter() - started
    except urllib.error.HTTPError as error:
        return error.code, error.read(), perf_counter() - started


async def call(method: str, path: str, token: str, body: object = None) -> tuple[int, bytes, float]:
    return await asyncio.get_running_loop().run_in_executor(
        POOL, partial(http, method, path, token, body)
    )


async def open_client(token: str) -> Client:
    socket = await connect(
        WS_URL,
        origin=Origin(BASE_URL),
        additional_headers={"Cookie": f"{settings.SESSION_COOKIE_NAME}={token}"},
    )
    return Client(token, socket)


async def read(run: Run, client: Client) -> None:
    loop = asyncio.get_running_loop()
    try:
        async for raw in client.socket:
            stamp = loop.time()
            frame = json.loads(raw)
            if frame["type"] == "message.created":
                run.received[frame["message"]["client_msg_id"]].append(stamp)
    except ConnectionClosed:
        pass


async def keep_active(clients: list[Client]) -> None:
    frame = json.dumps({"type": "activity", "activity": {"idle_ms": 0}})
    while True:
        for client in clients:
            try:
                await client.socket.send(frame)
            except ConnectionClosed:
                pass
        await asyncio.sleep(ACTIVITY_SECONDS)


async def bootstrap(run: Run, client: Client) -> None:
    elapsed = 0.0
    for path in BOOTSTRAP_PATHS:
        status, body, seconds = await call("GET", path, client.token)
        if status != 200:
            run.failures.append(f"bootstrap {path} answered {status}")
            return
        elapsed += seconds
        if path == "/api/v1/chats/":
            for chat in json.loads(body):
                run.members_of[chat["chat_id"]].append(client)
    run.bootstrap.append(elapsed)
    status, body, seconds = await call("GET", f"/api/v1/chats/{run.big_id}/members", client.token)
    if status != 200 or len(json.loads(body)) != USERS:
        run.failures.append(f"member list answered {status}")
        return
    run.member_lists.append(seconds)


async def send(run: Run, client: Client, chat_id: int) -> None:
    msg_id = str(uuid.uuid4())
    run.sent[msg_id] = (asyncio.get_running_loop().time(), chat_id)
    status, _, _ = await call(
        "POST",
        f"/api/v1/chats/{chat_id}/messages",
        client.token,
        {"text": f"capacity {msg_id}", "client_msg_id": msg_id},
    )
    if status != 201:
        run.failures.append(f"send answered {status}")


async def smoke(run: Run) -> None:
    await send(run, run.clients[0], run.big_id)
    msg_id, (t0, chat_id) = next(iter(run.sent.items()))
    expected = len(run.members_of[chat_id])
    loop = asyncio.get_running_loop()
    while len(run.received[msg_id]) < expected and loop.time() - t0 < DELIVERY_LIMIT_SECONDS:
        await asyncio.sleep(0.05)
    delivered = len(run.received[msg_id])
    problems = list(run.failures)
    if delivered < expected:
        problems.append(f"{delivered} of {expected} sockets got the message within 3 s")
    if problems:
        logger.error("CAPACITY SMOKE FAIL %s", "; ".join(problems))
        raise SystemExit(1)
    logger.info("CAPACITY SMOKE PASS")


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    assert (
        ROOMS <= CONNECTED and 5 * (ROOMS_PER_USER - 1) < ROOMS and 2 * FRIEND_OFFSETS < CONNECTED
    )
    tokens, big_id = await prepare()
    run = Run(big_id)
    run.clients = await limited(SOCKET_OPEN_CONCURRENCY, (open_client(t) for t in tokens))
    background = [asyncio.create_task(read(run, client)) for client in run.clients]
    background.append(asyncio.create_task(keep_active(run.clients)))
    try:
        await limited(64, (bootstrap(run, client) for client in run.clients))
        logger.info(
            "bootstrap: %s; member list: %s", timing(run.bootstrap), timing(run.member_lists)
        )
        if SMOKE:
            await smoke(run)
    finally:
        for task in background:
            task.cancel()
        await asyncio.gather(*(client.socket.close() for client in run.clients))
        POOL.shutdown(wait=False)


if __name__ == "__main__":
    uvloop.run(main())
