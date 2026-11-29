import asyncio
from collections.abc import Awaitable, Callable

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.member import MemberRole, MembershipCause
from app.schemas.room import RoomCreate, RoomVisibility
from app.schemas.room_invitation import InvitationCreate
from app.services.room import room_service
from app.services.room_invitation import room_invitation_service
from app.services.room_moderation import room_moderation_service

type Actor = tuple[int, Callable[[AsyncSession, User], Awaitable[object]]]


def new_session(engine) -> AsyncSession:
    return AsyncSession(engine, expire_on_commit=False, autoflush=False)


async def act(engine, actor: Actor) -> object:
    user_id, call = actor
    async with new_session(engine) as session:
        return await call(session, await session.get(User, user_id))


@pytest.fixture
def race(race_engine, wait_for_lock, hold_commit):
    async def run(held: Actor, waiting: Actor) -> tuple[object, object]:
        async with new_session(race_engine) as session_a, new_session(race_engine) as session_b:
            reached, gate = hold_commit(session_a)
            pid = await session_b.scalar(text("SELECT pg_backend_pid()"))
            tasks: list[asyncio.Task] = []
            try:
                for session, (user_id, call) in ((session_a, held), (session_b, waiting)):

                    async def go(session=session, user_id=user_id, call=call) -> object:
                        return await call(session, await session.get(User, user_id))

                    tasks.append(asyncio.create_task(go()))
                    if session is session_a:
                        await asyncio.wait_for(reached.wait(), 5)
                assert await wait_for_lock(pid)
            finally:
                gate.set()
                results = await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), 5)
        return results[0], results[1]

    return run


def assert_refused(result: object, status: int, detail: str) -> None:
    assert isinstance(result, HTTPException), result
    assert (result.status_code, result.detail) == (status, detail)


async def count(engine, sql: str, **params: int) -> int:
    async with engine.connect() as connection:
        return await connection.scalar(text(sql), params)


async def banned_members(engine) -> int:
    return await count(
        engine, "SELECT count(*) FROM chat_members JOIN room_bans USING (chat_id, user_id)"
    )


async def rooms_without_admin_owner(engine) -> int:
    return await count(
        engine,
        "SELECT count(*) FROM rooms r LEFT JOIN chat_members m ON m.chat_id = r.chat_id "
        "AND m.user_id = r.owner_id AND m.role = 'admin' WHERE m.user_id IS NULL",
    )


async def member_role(engine, chat_id: int, user_id: int) -> str | None:
    async with engine.connect() as connection:
        return await connection.scalar(
            text("SELECT role FROM chat_members WHERE chat_id = :c AND user_id = :u"),
            {"c": chat_id, "u": user_id},
        )


async def seed_room(
    engine, owner_id: int, member_ids: tuple[int, ...] = (), *, admin_ids: tuple[int, ...] = ()
) -> int:
    room = await act(
        engine,
        (
            owner_id,
            lambda s, u: room_service.create_room(s, obj_in=RoomCreate(name="lobby"), user=u),
        ),
    )
    chat_id = room.chat_id
    for member_id in member_ids + admin_ids:
        await act(
            engine, (member_id, lambda s, u: room_service.join_room(s, chat_id=chat_id, user=u))
        )
    for admin_id in admin_ids:
        await act(engine, (owner_id, set_role(chat_id, admin_id, MemberRole.admin)))
    return chat_id


def ban(chat_id: int, target_id: int) -> Callable[[AsyncSession, User], Awaitable[object]]:
    return lambda s, u: room_moderation_service.remove_member(
        s, chat_id=chat_id, target_id=target_id, cause=MembershipCause.banned, actor=u
    )


def set_role(
    chat_id: int, target_id: int, role: MemberRole
) -> Callable[[AsyncSession, User], Awaitable[object]]:
    return lambda s, u: room_moderation_service.change_role(
        s, chat_id=chat_id, target_id=target_id, role=role, actor=u
    )


async def test_a_member_banned_while_rejoining_ends_banned_and_not_a_member(
    race_engine, race, make_user
):
    alice, bob = await make_user("alice"), await make_user("bob")
    chat_id = await seed_room(race_engine, alice, (bob,))

    banning, joining = await race(
        (alice, ban(chat_id, bob)),
        (bob, lambda s, u: room_service.join_room(s, chat_id=chat_id, user=u)),
    )

    assert banning is None
    assert_refused(joining, 403, "You are banned from this room")
    assert await banned_members(race_engine) == 0
    assert await member_role(race_engine, chat_id, bob) is None
    assert await count(race_engine, "SELECT count(*) FROM room_bans WHERE user_id = :u", u=bob) == 1


async def test_a_ban_waiting_on_an_invitation_accept_removes_and_bans_the_new_member(
    race_engine, race, make_user
):
    alice, bob = await make_user("alice"), await make_user("bob")
    room = await act(
        race_engine,
        (
            alice,
            lambda s, u: room_service.create_room(
                s, obj_in=RoomCreate(name="lobby", visibility=RoomVisibility.private), user=u
            ),
        ),
    )
    chat_id = room.chat_id
    await act(
        race_engine,
        (
            alice,
            lambda s, u: room_invitation_service.invite(
                s, chat_id=chat_id, obj_in=InvitationCreate(username="bob"), inviter=u
            ),
        ),
    )

    accepting, banning = await race(
        (bob, lambda s, u: room_invitation_service.accept(s, chat_id=chat_id, user=u)),
        (alice, ban(chat_id, bob)),
    )

    assert accepting is not None
    assert banning is None
    assert await banned_members(race_engine) == 0
    assert await member_role(race_engine, chat_id, bob) is None
    assert await count(race_engine, "SELECT count(*) FROM room_bans WHERE user_id = :u", u=bob) == 1


async def test_a_ban_by_an_admin_demoted_meanwhile_is_refused_and_the_room_keeps_its_owner(
    race_engine, race, make_user
):
    alice, carol, dave = await make_user("alice"), await make_user("carol"), await make_user("dave")
    chat_id = await seed_room(race_engine, alice, (dave,), admin_ids=(carol,))

    demoting, banning = await race(
        (alice, set_role(chat_id, carol, MemberRole.member)), (carol, ban(chat_id, dave))
    )

    assert demoting is not None
    assert_refused(banning, 403, "Only room admins can do this")
    assert await member_role(race_engine, chat_id, dave) == "member"
    assert await count(race_engine, "SELECT count(*) FROM room_bans") == 0
    assert await rooms_without_admin_owner(race_engine) == 0


@pytest.mark.parametrize(
    ("target_call", "detail"),
    [
        (lambda chat_id, owner: ban(chat_id, owner), "Only the owner can ban an admin"),
        (
            lambda chat_id, owner: set_role(chat_id, owner, MemberRole.member),
            "The owner cannot lose admin rights",
        ),
    ],
    ids=["ban", "demote"],
)
async def test_an_admin_made_by_the_owner_cannot_ban_or_demote_the_owner(
    race_engine, race, make_user, target_call, detail
):
    alice, carol = await make_user("alice"), await make_user("carol")
    chat_id = await seed_room(race_engine, alice, (carol,))

    promoting, attacking = await race(
        (alice, set_role(chat_id, carol, MemberRole.admin)), (carol, target_call(chat_id, alice))
    )

    assert promoting is not None
    assert_refused(attacking, 403, detail)
    assert await member_role(race_engine, chat_id, alice) == "admin"
    assert await count(race_engine, "SELECT count(*) FROM rooms WHERE owner_id = :u", u=alice) == 1
    assert (
        await count(race_engine, "SELECT count(*) FROM room_bans WHERE user_id = :u", u=alice) == 0
    )
    assert await rooms_without_admin_owner(race_engine) == 0
