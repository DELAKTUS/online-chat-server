import pytest
import pytest_asyncio

from app import policy
from app.models.room import Room
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.friendship import friendship_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user_ban import user_ban_repository
from tests.test_repositories.test_friendship import ordered


async def make_chat(db, *member_ids: int, role: str = "member") -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    for member_id in member_ids:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat.id, "user_id": member_id, "role": role}
        )
    await db.commit()
    return chat.id


@pytest_asyncio.fixture(loop_scope="session")
async def shared_chat_id(db, user):
    return await make_chat(db, user.id)


async def test_member_can_read_and_post(db, user, shared_chat_id):
    assert await policy.can_read_chat(db, user_id=user.id, chat_id=shared_chat_id)
    assert await policy.can_post(db, user_id=user.id, chat_id=shared_chat_id)


async def test_non_member_cannot_read_or_post(db, bob, shared_chat_id):
    assert not await policy.can_read_chat(db, user_id=bob.id, chat_id=shared_chat_id)
    assert not await policy.can_post(db, user_id=bob.id, chat_id=shared_chat_id)


async def test_readable_chat_ids_are_only_the_callers_chats(db, user, bob, shared_chat_id):
    await make_chat(db, bob.id)
    assert await policy.readable_chat_ids(db, user_id=user.id) == [shared_chat_id]


async def make_room(db, owner_id: int, name: str, visibility: str = "public") -> int:
    chat_id = await make_chat(db, owner_id, role="admin")
    await room_repository.create(
        db,
        obj_in={"chat_id": chat_id, "name": name, "visibility": visibility, "owner_id": owner_id},
    )
    await db.commit()
    return chat_id


async def test_banned_room_ids_are_the_callers_bans_among_the_given_chats(db, user, bob):
    banned = await make_room(db, user.id, "banned")
    free = await make_room(db, user.id, "free")
    banned_other = await make_room(db, user.id, "other")
    await room_ban_repository.create(
        db, obj_in={"chat_id": banned, "user_id": bob.id, "banned_by": user.id}
    )
    await room_ban_repository.create(
        db, obj_in={"chat_id": free, "user_id": user.id, "banned_by": user.id}
    )
    await room_ban_repository.create(
        db, obj_in={"chat_id": banned_other, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()

    assert await policy.banned_room_ids(db, user_id=bob.id, chat_ids=[banned, free]) == {banned}
    assert await policy.banned_room_ids(db, user_id=bob.id, chat_ids=[]) == set()


async def test_join_refusal_is_none_for_a_public_room_without_a_ban(db, user, bob):
    room = await room_repository.get(db, await make_room(db, user.id, "open"))

    assert await policy.join_refusal(db, room=room, user_id=bob.id) is None


async def test_join_refusal_names_a_private_room(db, user, bob):
    room = await room_repository.get(db, await make_room(db, user.id, "secret", "private"))

    assert (
        await policy.join_refusal(db, room=room, user_id=bob.id)
        == "This room can be joined only by invitation"
    )


async def test_join_refusal_names_a_ban_only_for_the_banned_user(db, user, bob):
    chat_id = await make_room(db, user.id, "banned")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()
    room = await room_repository.get(db, chat_id)

    assert (
        await policy.join_refusal(db, room=room, user_id=bob.id) == "You are banned from this room"
    )
    assert await policy.join_refusal(db, room=room, user_id=user.id) is None


async def test_room_ban_refusal_names_a_ban_only_for_the_banned_user(db, user, bob):
    chat_id = await make_room(db, user.id, "banned", "private")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()

    assert (
        await policy.room_ban_refusal(db, chat_id=chat_id, user_id=bob.id)
        == "You are banned from this room"
    )
    assert await policy.room_ban_refusal(db, chat_id=chat_id, user_id=user.id) is None


async def test_presence_is_visible_when_the_topic_sets_overlap():
    assert policy.can_see_presence(
        viewer_topics={"user:1", "chat:7"}, subject_topics={"user:2", "chat:7"}
    )


async def test_presence_is_hidden_when_the_topic_sets_are_disjoint():
    assert not policy.can_see_presence(
        viewer_topics={"user:1", "chat:7"}, subject_topics={"user:2", "chat:8"}
    )


async def test_only_a_non_owner_can_leave(db, user, bob):
    room = await room_repository.get(db, await make_room(db, user.id, "leaving"))

    assert not policy.can_leave(room=room, user_id=user.id)
    assert policy.can_leave(room=room, user_id=bob.id)


OWNER, ADMIN, MEMBER = 1, 2, 3
OWNER_TEXT = "The owner cannot leave the room"
ADMIN_TEXT = "Only the owner can ban an admin"


@pytest.mark.parametrize(
    ("actor_id", "target_id", "target_role", "refusal"),
    [
        (OWNER, OWNER, "admin", OWNER_TEXT),
        (OWNER, ADMIN, "admin", None),
        (OWNER, MEMBER, "member", None),
        (ADMIN, OWNER, "admin", ADMIN_TEXT),
        (ADMIN, ADMIN, "admin", ADMIN_TEXT),
        (ADMIN, 4, "admin", ADMIN_TEXT),
        (ADMIN, MEMBER, "member", None),
    ],
)
def test_removal_refusal_follows_the_owner_and_admin_matrix(
    actor_id, target_id, target_role, refusal
):
    room = Room(chat_id=1, owner_id=OWNER)

    assert (
        policy.removal_refusal(
            room=room, actor_id=actor_id, target_id=target_id, target_role=target_role
        )
        == refusal
    )


@pytest.mark.parametrize(
    ("actor_id", "target_id", "refusal"),
    [
        (OWNER, OWNER, "The owner cannot lose admin rights"),
        (ADMIN, OWNER, "The owner cannot lose admin rights"),
        (ADMIN, ADMIN, "You cannot remove your own admin rights"),
        (OWNER, ADMIN, None),
        (ADMIN, 4, None),
    ],
)
def test_demotion_refusal_protects_the_owner_and_the_actor(actor_id, target_id, refusal):
    room = Room(chat_id=1, owner_id=OWNER)

    assert policy.demotion_refusal(room=room, actor_id=actor_id, target_id=target_id) == refusal


async def test_can_delete_message_lets_a_room_admin_delete_any_message_in_that_room_only(
    db, user, bob
):
    own_room = await make_room(db, user.id, "own")
    other_room = await make_room(db, bob.id, "other")
    await chat_member_repository.create(
        db, obj_in={"chat_id": other_room, "user_id": user.id, "role": "member"}
    )
    await db.commit()

    assert await policy.can_delete_message(db, user_id=user.id, chat_id=own_room, author_id=bob.id)
    assert await policy.can_delete_message(db, user_id=user.id, chat_id=own_room, author_id=None)
    assert not await policy.can_delete_message(
        db, user_id=user.id, chat_id=other_room, author_id=bob.id
    )
    assert await policy.can_delete_message(
        db, user_id=user.id, chat_id=other_room, author_id=user.id
    )


async def test_can_delete_message_refuses_the_other_member_of_a_dialog(db, user, bob):
    dialog = await chat_repository.create(db, obj_in={"kind": "dm"})
    dialog_id = dialog.id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": dialog_id, "user_id": member.id, "role": "admin"}
        )
    await db.commit()
    await befriend(db, user, bob)

    assert not await policy.can_delete_message(
        db, user_id=user.id, chat_id=dialog_id, author_id=bob.id
    )
    assert await policy.can_delete_message(
        db, user_id=user.id, chat_id=dialog_id, author_id=user.id
    )


async def test_is_room_admin_is_true_for_admins_only(db, user, bob):
    chat_id = await make_room(db, user.id, "admins")
    owner_row = await chat_member_repository.get(db, (chat_id, user.id))
    await chat_member_repository.update(db, db_obj=owner_row, obj_in={"role": "admin"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()

    assert await policy.is_room_admin(db, chat_id=chat_id, user_id=user.id)
    assert not await policy.is_room_admin(db, chat_id=chat_id, user_id=bob.id)
    assert not await policy.is_room_admin(db, chat_id=chat_id + 1000, user_id=user.id)


async def test_is_room_admin_is_false_in_a_dialog(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "dm"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "admin"}
    )
    await db.commit()

    assert not await policy.is_room_admin(db, chat_id=chat_id, user_id=user.id)


async def befriend(db, a, b) -> None:
    await friendship_repository.create(db, obj_in=ordered(a, b))
    await db.commit()


async def ban(db, banner, banned) -> None:
    await user_ban_repository.create(db, obj_in={"banner_id": banner.id, "banned_id": banned.id})
    await db.commit()


async def test_messaging_is_not_allowed_without_a_friendship(db, user, bob):
    assert not await policy.messaging_allowed(db, user_a=user.id, user_b=bob.id)


async def test_messaging_is_allowed_between_friends_in_both_argument_orders(db, user, bob):
    await befriend(db, user, bob)

    assert await policy.messaging_allowed(db, user_a=user.id, user_b=bob.id)
    assert await policy.messaging_allowed(db, user_a=bob.id, user_b=user.id)


@pytest.mark.parametrize("banner_is_alice", [True, False])
async def test_a_ban_in_either_direction_stops_messaging_between_friends(
    db, user, bob, banner_is_alice
):
    await befriend(db, user, bob)
    banner, banned = (user, bob) if banner_is_alice else (bob, user)
    await ban(db, banner, banned)

    assert not await policy.messaging_allowed(db, user_a=user.id, user_b=bob.id)
    assert not await policy.messaging_allowed(db, user_a=bob.id, user_b=user.id)


async def test_banned_either_way_reads_both_directions(db, user, bob, carol):
    await ban(db, user, bob)

    assert await policy.banned_either_way(db, user_a=user.id, user_b=bob.id)
    assert await policy.banned_either_way(db, user_a=bob.id, user_b=user.id)
    assert not await policy.banned_either_way(db, user_a=user.id, user_b=carol.id)


async def test_has_banned_reads_the_directed_row_only(db, user, bob):
    await ban(db, user, bob)

    assert await policy.has_banned(db, banner_id=user.id, banned_id=bob.id)
    assert not await policy.has_banned(db, banner_id=bob.id, banned_id=user.id)


READ_ONLY = "This conversation is read-only"
NOT_MEMBER = "You are not a member of this chat"


async def make_dialog(db, *members) -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "dm"})
    chat_id = chat.id
    for member in members:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    await db.commit()
    return chat_id


async def refusals(db, chat_id: int, *users) -> list[tuple[str | None, bool]]:
    return [
        (
            await policy.post_refusal(db, user_id=member.id, chat_id=chat_id),
            await policy.can_post(db, user_id=member.id, chat_id=chat_id),
        )
        for member in users
    ]


async def test_post_refusal_in_a_room_names_only_a_missing_membership(
    db, user, bob, shared_chat_id
):
    assert await refusals(db, shared_chat_id, user, bob) == [(None, True), (NOT_MEMBER, False)]


async def test_post_refusal_is_none_for_both_friends_of_a_dialog(db, user, bob):
    chat_id = await make_dialog(db, user, bob)
    await befriend(db, user, bob)

    assert await refusals(db, chat_id, user, bob) == [(None, True), (None, True)]


async def test_post_refusal_names_a_stranger_who_is_not_in_the_dialog(db, user, bob, carol):
    chat_id = await make_dialog(db, user, bob)
    await befriend(db, user, bob)

    assert await refusals(db, chat_id, carol) == [(NOT_MEMBER, False)]


async def test_post_refusal_makes_a_dialog_read_only_for_both_without_a_friendship(db, user, bob):
    chat_id = await make_dialog(db, user, bob)

    assert await refusals(db, chat_id, user, bob) == [(READ_ONLY, False), (READ_ONLY, False)]


@pytest.mark.parametrize("banner_is_alice", [True, False])
async def test_post_refusal_makes_a_dialog_read_only_for_both_after_a_ban(
    db, user, bob, banner_is_alice
):
    chat_id = await make_dialog(db, user, bob)
    await befriend(db, user, bob)
    banner, banned = (user, bob) if banner_is_alice else (bob, user)
    await ban(db, banner, banned)

    assert await refusals(db, chat_id, user, bob) == [(READ_ONLY, False), (READ_ONLY, False)]


async def test_post_refusal_makes_a_dialog_read_only_when_the_partner_row_is_gone(db, user, bob):
    chat_id = await make_dialog(db, user)
    await befriend(db, user, bob)

    assert await refusals(db, chat_id, user) == [(READ_ONLY, False)]


async def test_frozen_dialog_ids_follow_friendship_and_bans_and_never_list_rooms(db, user, bob):
    dialog_id = await make_dialog(db, user, bob)
    await make_chat(db, user.id, bob.id)

    assert await policy.frozen_dialog_ids(db, user_id=user.id) == [dialog_id]

    await befriend(db, user, bob)

    assert await policy.frozen_dialog_ids(db, user_id=user.id) == []
    assert await policy.frozen_dialog_ids(db, user_id=bob.id) == []

    await ban(db, bob, user)

    assert await policy.frozen_dialog_ids(db, user_id=user.id) == [dialog_id]
    assert await policy.frozen_dialog_ids(db, user_id=bob.id) == [dialog_id]


async def test_frozen_dialog_ids_lists_a_dialog_whose_partner_row_is_gone(db, user, bob):
    dialog_id = await make_dialog(db, user)
    await befriend(db, user, bob)

    assert await policy.frozen_dialog_ids(db, user_id=user.id) == [dialog_id]
