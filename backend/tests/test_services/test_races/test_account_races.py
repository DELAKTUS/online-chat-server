import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.models.user import User
from app.realtime.hub import hub
from app.repositories.message import message_repository
from app.repositories.user import user_repository
from app.schemas.friend_request import FriendRequestCreate
from app.schemas.member import MembershipCause
from app.schemas.room import RoomCreate, RoomVisibility
from app.schemas.room_invitation import InvitationCreate
from app.schemas.user import AccountDelete
from app.schemas.user_ban import UserBanCreate
from app.services.auth import auth_service
from app.services.friend_request import friend_request_service
from app.services.room import room_service
from app.services.room_invitation import room_invitation_service
from app.services.user import user_service
from app.services.user_ban import user_ban_service
from tests.test_services.test_races.conftest import new_session
from tests.test_services.test_races.test_room_races import (
    act,
    assert_refused,
    count,
    seed_room,
    seed_upload,
    send_with,
)

type Call = Callable[[AsyncSession, User], Awaitable[object]]


@pytest.fixture(autouse=True)
def password_always_right(monkeypatch):
    async def right(*_: str) -> bool:
        return True

    monkeypatch.setattr("app.services.user.verify_password", right)


@pytest.fixture
def pause_create(monkeypatch):
    def pause(session: AsyncSession) -> tuple[asyncio.Event, asyncio.Event]:
        reached, gate = asyncio.Event(), asyncio.Event()
        create = message_repository.create

        async def paused(db: AsyncSession, *, obj_in: dict) -> Message:
            if db is session:
                reached.set()
                await gate.wait()
            return await create(db, obj_in=obj_in)

        monkeypatch.setattr(message_repository, "create", paused)
        return reached, gate

    return pause


@pytest.fixture
def count_user_locks(monkeypatch):
    def watch(pause_first: bool = False) -> tuple[list[int], asyncio.Event, asyncio.Event]:
        calls: list[int] = []
        reached, gate = asyncio.Event(), asyncio.Event()
        lock = user_repository.lock

        async def counting(db: AsyncSession, *, user_id: int) -> None:
            calls.append(user_id)
            if pause_first and len(calls) == 1:
                reached.set()
                await gate.wait()
            await lock(db, user_id=user_id)

        monkeypatch.setattr(user_repository, "lock", counting)
        return calls, reached, gate

    return watch


@asynccontextmanager
async def pinned_session(engine) -> AsyncIterator[tuple[AsyncSession, int]]:
    async with engine.connect() as connection:
        pid = await connection.scalar(text("SELECT pg_backend_pid()"))
        await connection.commit()
        async with AsyncSession(
            bind=connection, expire_on_commit=False, autoflush=False
        ) as session:
            yield session, pid


def start(session: AsyncSession, user_id: int, call: Call) -> asyncio.Task:
    async def go() -> object:
        return await call(session, await session.get(User, user_id))

    return asyncio.create_task(go())


async def finish(tasks: list[asyncio.Task]) -> list[object]:
    return await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), 8)


def delete_account(session: AsyncSession, user: User) -> Awaitable[None]:
    return user_service.delete_account(
        session, user=user, obj_in=AccountDelete(current_password="irrelevant")
    )


async def create_private_room(engine, owner_id: int) -> int:
    room = await act(
        engine,
        (
            owner_id,
            lambda s, u: room_service.create_room(
                s, obj_in=RoomCreate(name="den", visibility=RoomVisibility.private), user=u
            ),
        ),
    )
    return room.chat_id


async def assert_nothing_left_of_rooms(engine) -> None:
    for table in ("chats", "rooms", "chat_members", "messages"):
        assert await count(engine, f"SELECT count(*) FROM {table}") == 0, table


async def test_a_join_waiting_on_the_owners_deletion_answers_404_and_the_room_is_gone(
    race_engine, race, make_user
):
    alice, bob = await make_user("alice"), await make_user("bob")
    chat_id = await seed_room(race_engine, alice)

    deleting, joining = await race(
        (alice, delete_account),
        (bob, lambda s, u: room_service.join_room(s, chat_id=chat_id, user=u)),
    )

    assert deleting is None
    assert_refused(joining, 404, "Room not found")
    await assert_nothing_left_of_rooms(race_engine)


async def test_a_deletion_waiting_on_a_join_removes_the_room_and_revokes_the_new_member(
    race_engine, race, make_user, monkeypatch
):
    alice, bob = await make_user("alice"), await make_user("bob")
    chat_id = await seed_room(race_engine, alice)
    revoked: list[tuple[int, int, MembershipCause]] = []

    async def record(user_id: int, room_id: int, cause: MembershipCause) -> None:
        revoked.append((user_id, room_id, cause))

    monkeypatch.setattr(hub, "revoke_membership", record)

    joining, deleting = await race(
        (bob, lambda s, u: room_service.join_room(s, chat_id=chat_id, user=u)),
        (alice, delete_account),
    )

    assert joining is not None
    assert deleting is None
    await assert_nothing_left_of_rooms(race_engine)
    assert (bob, chat_id, MembershipCause.deleted) in revoked


async def test_the_owners_invitation_waiting_on_the_deletion_answers_404(
    race_engine, race, make_user
):
    alice = await make_user("alice")
    await make_user("carol")
    chat_id = await create_private_room(race_engine, alice)

    deleting, inviting = await race(
        (alice, delete_account),
        (
            alice,
            lambda s, u: room_invitation_service.invite(
                s, chat_id=chat_id, obj_in=InvitationCreate(username="carol"), inviter=u
            ),
        ),
    )

    assert deleting is None
    assert_refused(inviting, 404, "Room not found")
    assert await count(race_engine, "SELECT count(*) FROM room_invitations") == 0


async def test_the_owners_send_paused_before_its_insert_and_the_deletion_both_finish(
    race_engine, make_user, wait_for_lock, pause_create
):
    alice = await make_user("alice")
    chat_id = await seed_room(race_engine, alice)
    async with new_session(race_engine) as session_a, pinned_session(race_engine) as (b, pid_b):
        pid_a = await session_a.scalar(text("SELECT pg_backend_pid()"))
        reached, gate = pause_create(session_a)
        tasks = [start(session_a, alice, send_with(chat_id))]
        try:
            await asyncio.wait_for(reached.wait(), 5)
            tasks.append(start(b, alice, delete_account))
            assert await wait_for_lock(pid_b)
            gate.set()
            assert not await wait_for_lock(pid_a, timeout=0.5)
        finally:
            gate.set()
            sent, deleted = await finish(tasks)

    assert isinstance(sent, Message)
    assert deleted is None
    await assert_nothing_left_of_rooms(race_engine)
    assert await count(race_engine, "SELECT count(*) FROM users") == 0


async def test_a_room_created_after_the_first_lock_pass_restarts_the_deletion_without_a_deadlock(
    race_engine, make_user, wait_for_lock, pause_create, count_user_locks
):
    alice = await make_user("alice")
    await seed_room(race_engine, alice)
    lock_calls, first_pass_done, first_pass_gate = count_user_locks(pause_first=True)
    async with new_session(race_engine) as session_a, pinned_session(race_engine) as (b, pid_b):
        pid_a = await session_a.scalar(text("SELECT pg_backend_pid()"))
        reached, gate = pause_create(session_a)
        tasks = [start(b, alice, delete_account)]
        try:
            await asyncio.wait_for(first_pass_done.wait(), 5)
            second = await act(
                race_engine,
                (
                    alice,
                    lambda s, u: room_service.create_room(
                        s, obj_in=RoomCreate(name="second"), user=u
                    ),
                ),
            )
            tasks.append(start(session_a, alice, send_with(second.chat_id)))
            await asyncio.wait_for(reached.wait(), 5)
            first_pass_gate.set()
            assert await wait_for_lock(pid_b)
            gate.set()
            assert not await wait_for_lock(pid_a, timeout=0.5)
        finally:
            first_pass_gate.set()
            gate.set()
            deleted, sent = await finish(tasks)

    assert deleted is None
    assert isinstance(sent, Message)
    assert len(lock_calls) == 2
    await assert_nothing_left_of_rooms(race_engine)
    assert await count(race_engine, "SELECT count(*) FROM users") == 0


async def test_a_deletion_aborted_by_a_cascade_deadlock_restarts_and_leaves_the_message_authorless(
    race_engine, make_user, wait_for_lock, pause_create, count_user_locks, upload_dir: Path
):
    alice, carol = await make_user("alice"), await make_user("carol")
    chat_id = await seed_room(race_engine, carol, (alice,))
    attachment_id = await seed_upload(race_engine, upload_dir, chat_id, alice)
    lock_calls, _, _ = count_user_locks()
    async with new_session(race_engine) as session_a, pinned_session(race_engine) as (b, pid_b):
        reached, gate = pause_create(session_a)
        tasks = [start(session_a, alice, send_with(chat_id, attachment_id))]
        try:
            await asyncio.wait_for(reached.wait(), 5)
            tasks.append(start(b, alice, delete_account))
            assert await wait_for_lock(pid_b)
            gate.set()
        finally:
            gate.set()
            sent, deleted = await finish(tasks)

    assert isinstance(sent, Message)
    assert deleted is None
    assert len(lock_calls) == 2
    assert await count(race_engine, "SELECT count(*) FROM users WHERE id = :u", u=alice) == 0
    assert (
        await count(
            race_engine,
            "SELECT count(*) FROM messages WHERE chat_id = :c AND author_id IS NULL",
            c=chat_id,
        )
        == 1
    )
    assert (
        await count(
            race_engine,
            "SELECT count(*) FROM attachments "
            "WHERE uploader_id IS NULL AND message_seq IS NOT NULL",
        )
        == 1
    )


async def assert_name_taken(registration: Awaitable[object]) -> None:
    with pytest.raises(HTTPException) as refused:
        await registration
    assert (refused.value.status_code, refused.value.detail) == (409, "Username already taken")


def register(session: AsyncSession, email: str) -> Awaitable[User]:
    return auth_service.create_user(
        session, email=email, username="alice", password="correct-horse-battery"
    )


async def test_registering_a_name_under_deletion_is_refused_at_once_and_stays_retired(
    race_engine, make_user, wait_for_lock, hold_commit
):
    alice = await make_user("alice")
    async with new_session(race_engine) as session_a, new_session(race_engine) as session_b:
        reached, gate = hold_commit(session_a)
        pid_b = await session_b.scalar(text("SELECT pg_backend_pid()"))
        deleting = start(session_a, alice, delete_account)
        try:
            await asyncio.wait_for(reached.wait(), 5)
            registering = asyncio.create_task(register(session_b, "new@example.com"))
            assert not await wait_for_lock(pid_b, timeout=0.5)
            await assert_name_taken(asyncio.wait_for(registering, 1))
        finally:
            gate.set()
            await finish([deleting])

    async with new_session(race_engine) as session:
        await assert_name_taken(register(session, "again@example.com"))
    assert await count(race_engine, "SELECT count(*) FROM usernames WHERE username = 'alice'") == 1
    assert await count(race_engine, "SELECT count(*) FROM users") == 0


def send_request(session: AsyncSession, user: User) -> Awaitable[object]:
    return friend_request_service.send(
        session, sender=user, obj_in=FriendRequestCreate(username="alice")
    )


def ban_user(session: AsyncSession, user: User) -> Awaitable[object]:
    return user_ban_service.ban(session, banner=user, obj_in=UserBanCreate(username="alice"))


@pytest.mark.parametrize(
    ("table", "call"),
    [("friend_requests", send_request), ("user_bans", ban_user)],
    ids=["friend_request", "user_ban"],
)
async def test_a_request_naming_a_user_whose_deletion_commits_answers_404_and_writes_nothing(
    race_engine, race, make_user, table, call
):
    alice, bob = await make_user("alice"), await make_user("bob")

    deleting, requesting = await race((alice, delete_account), (bob, call))

    assert deleting is None
    assert_refused(requesting, 404, 'No user named "alice"')
    assert await count(race_engine, f"SELECT count(*) FROM {table}") == 0


async def test_an_invitation_naming_a_user_whose_deletion_commits_answers_404_and_writes_nothing(
    race_engine, race, make_user
):
    alice, bob = await make_user("alice"), await make_user("bob")
    chat_id = await create_private_room(race_engine, bob)

    deleting, inviting = await race(
        (alice, delete_account),
        (
            bob,
            lambda s, u: room_invitation_service.invite(
                s, chat_id=chat_id, obj_in=InvitationCreate(username="alice"), inviter=u
            ),
        ),
    )

    assert deleting is None
    assert_refused(inviting, 404, 'No user named "alice"')
    assert await count(race_engine, "SELECT count(*) FROM room_invitations") == 0
