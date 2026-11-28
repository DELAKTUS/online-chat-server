import asyncio
import json
from typing import cast

import pytest
from fastapi import WebSocket

from app.realtime.hub import Connection, Hub
from app.schemas.events import MemberLeft, MemberRef, TypingSignal, TypingStarted
from app.schemas.member import MembershipCause


class FakeSocket:
    def __init__(self, *, close_error: Exception | None = None) -> None:
        self.closes: list[int] = []
        self.close_error = close_error

    async def send_text(self, text: str) -> None:
        await asyncio.Event().wait()

    async def close(self, code: int) -> None:
        self.closes.append(code)
        if self.close_error:
            raise self.close_error


@pytest.fixture
def hub() -> Hub:
    return Hub()


def connect(
    hub: Hub, *, user_id: int = 1, session_id: int = 1, socket: FakeSocket | None = None
) -> Connection:
    connection = Connection(
        cast(WebSocket, socket or FakeSocket()), user_id=user_id, session_id=session_id
    )
    hub.register(connection)
    return connection


def frames(connection: Connection) -> list[dict]:
    return [json.loads(connection.queue.get_nowait()) for _ in range(connection.queue.qsize())]


async def settle(hub: Hub) -> None:
    await asyncio.gather(*list(hub.closers))


def left(chat_id: int, user_id: int) -> MemberLeft:
    return MemberLeft(member=MemberRef(chat_id=chat_id, user_id=user_id))


async def test_publish_to_a_full_queue_closes_the_connection_once_without_waiting(hub):
    socket = FakeSocket()
    connection = connect(hub, socket=socket)
    for _ in range(256):
        hub.publish("user:1", left(7, 2))
    assert connection.queue.full()
    assert socket.closes == []

    hub.publish("user:1", left(7, 2))
    hub.publish("user:1", left(7, 2))
    await settle(hub)

    assert socket.closes == [1013]


async def test_publish_of_a_droppable_event_to_a_full_queue_skips_it_and_keeps_the_connection(hub):
    socket = FakeSocket()
    connection = connect(hub, socket=socket)
    for _ in range(256):
        hub.publish("user:1", left(7, 2))

    hub.publish(
        "user:1",
        TypingStarted(typing=TypingSignal(chat_id=7, user_id=2, username="bob")),
        droppable=True,
    )
    await settle(hub)

    assert socket.closes == []
    assert not connection.closing
    assert connection.queue.qsize() == 256


async def test_close_twice_sends_one_close_frame(hub):
    socket = FakeSocket()
    connection = connect(hub, socket=socket)

    hub.close(connection, 4401)
    hub.close(connection, 4401)
    await settle(hub)

    assert socket.closes == [4401]


async def test_close_on_an_already_gone_socket_raises_nothing(hub):
    connection = connect(hub, socket=FakeSocket(close_error=RuntimeError("gone")))

    hub.close(connection, 4401)

    await settle(hub)


async def test_subscribe_user_reaches_every_connection_of_that_user_only(hub):
    first = connect(hub, user_id=1, session_id=1)
    second = connect(hub, user_id=1, session_id=2)
    other = connect(hub, user_id=2, session_id=3)

    hub.subscribe_user(1, "chat:7")
    hub.publish("chat:7", left(7, 9))

    assert len(frames(first)) == len(frames(second)) == 1
    assert frames(other) == []
    assert hub.topics["chat:7"] == {first, second}


async def test_unsubscribe_user_stops_further_chat_frames(hub):
    connection = connect(hub)
    hub.subscribe_user(1, "chat:7")
    hub.publish("chat:7", left(7, 9))
    assert len(frames(connection)) == 1

    hub.unsubscribe_user(1, "chat:7")
    hub.publish("chat:7", left(7, 9))

    assert frames(connection) == []
    assert "chat:7" not in hub.topics


async def test_close_session_closes_only_that_sessions_sockets(hub):
    sockets = [FakeSocket() for _ in range(3)]
    connect(hub, session_id=10, socket=sockets[0])
    connect(hub, session_id=10, socket=sockets[1])
    connect(hub, session_id=11, socket=sockets[2])

    hub.close_session(10, 4401)
    await settle(hub)

    assert [s.closes for s in sockets] == [[4401], [4401], []]


async def test_close_user_closes_every_socket_of_that_user(hub):
    mine = [FakeSocket(), FakeSocket()]
    theirs = FakeSocket()
    connect(hub, user_id=1, session_id=10, socket=mine[0])
    connect(hub, user_id=1, session_id=11, socket=mine[1])
    connect(hub, user_id=2, session_id=12, socket=theirs)

    hub.close_user(1, 4401)
    await settle(hub)

    assert [s.closes for s in mine] == [[4401], [4401]]
    assert theirs.closes == []


async def test_revoke_membership_tells_the_leaver_and_the_rest_and_drops_the_topic(hub):
    leaver = connect(hub, user_id=1, session_id=1)
    member = connect(hub, user_id=2, session_id=2)
    hub.subscribe(leaver, "chat:7")
    hub.subscribe(member, "chat:7")

    await hub.revoke_membership(1, 7, MembershipCause.left)

    assert frames(leaver) == [
        {"type": "membership.revoked", "membership": {"chat_id": 7, "cause": "left"}}
    ]
    assert frames(member) == [{"type": "member.left", "member": {"chat_id": 7, "user_id": 1}}]
    assert hub.topics["chat:7"] == {member}


async def test_revoke_membership_for_a_deleted_room_sends_no_member_left(hub):
    member = connect(hub, user_id=1, session_id=1)
    rest = connect(hub, user_id=2, session_id=2)
    hub.subscribe(member, "chat:7")
    hub.subscribe(rest, "chat:7")

    await hub.revoke_membership(1, 7, MembershipCause.deleted)

    assert frames(member) == [
        {"type": "membership.revoked", "membership": {"chat_id": 7, "cause": "deleted"}}
    ]
    assert frames(rest) == []
    assert hub.topics["chat:7"] == {rest}


async def test_revoke_membership_for_a_ban_still_sends_member_left(hub):
    banned = connect(hub, user_id=1, session_id=1)
    rest = connect(hub, user_id=2, session_id=2)
    hub.subscribe(banned, "chat:7")
    hub.subscribe(rest, "chat:7")

    await hub.revoke_membership(1, 7, MembershipCause.banned)

    assert frames(rest) == [{"type": "member.left", "member": {"chat_id": 7, "user_id": 1}}]


async def test_revoke_membership_unsubscribes_open_sockets_before_waiting_for_the_user_lock(hub):
    banned = connect(hub, user_id=1, session_id=1)
    hub.subscribe(banned, "chat:7")

    async with hub.user_locks[1]:
        revoke = asyncio.create_task(hub.revoke_membership(1, 7, MembershipCause.banned))
        await asyncio.sleep(0)
        assert not revoke.done()
        assert "chat:7" not in hub.topics
        assert frames(banned) == []

    await revoke
    assert frames(banned) == [
        {"type": "membership.revoked", "membership": {"chat_id": 7, "cause": "banned"}}
    ]
