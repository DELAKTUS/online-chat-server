import pytest
from sqlalchemy import text

from app.repositories.chat_member import UNREAD_CAP, chat_member_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user_ban import user_ban_repository
from tests.test_api.test_friend_requests import befriend
from tests.test_repositories.test_friendship import ordered

CHATS_URL = "/api/v1/chats/"
ROOMS_URL = "/api/v1/rooms/"


async def make_room(client, name: str, visibility: str = "public") -> int:
    response = await client.post(ROOMS_URL, json={"name": name, "visibility": visibility})
    assert response.status_code == 201
    return response.json()["chat_id"]


async def test_chat_list_holds_the_rooms_the_caller_belongs_to_with_room_objects(
    signed_in_client, bob_client
):
    alpha = await make_room(signed_in_client, "alpha")
    beta = await make_room(signed_in_client, "beta", "private")
    assert (await bob_client.post(f"{ROOMS_URL}{alpha}/join")).status_code == 201

    alice_items = (await signed_in_client.get(CHATS_URL)).json()
    bob_items = (await bob_client.get(CHATS_URL)).json()

    assert sorted(item["chat_id"] for item in alice_items) == sorted([alpha, beta])
    assert {item["kind"] for item in alice_items} == {"room"}
    by_name = {item["room"]["name"]: item["room"] for item in alice_items}
    assert by_name["alpha"]["visibility"] == "public"
    assert by_name["beta"]["visibility"] == "private"
    assert by_name["alpha"]["owner"]["username"] == "alice"
    assert all(
        (item["partner_id"], item["partner"], item["can_post"]) == (None, None, True)
        for item in alice_items + bob_items
    )
    assert [item["chat_id"] for item in bob_items] == [alpha]
    assert bob_items[0]["room"]["chat_id"] == alpha


async def test_chat_list_drops_a_room_the_caller_left(db, bob, signed_in_client, bob_client):
    alpha = await make_room(signed_in_client, "alpha")
    await bob_client.post(f"{ROOMS_URL}{alpha}/join")
    assert len((await bob_client.get(CHATS_URL)).json()) == 1

    await chat_member_repository.remove(db, id=(alpha, bob.id))

    assert (await bob_client.get(CHATS_URL)).json() == []


async def shared_room(client, other) -> int:
    chat_id = await make_room(client, "alpha")
    assert (await other.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    return chat_id


async def unread_of(client, chat_id: int) -> dict:
    items = (await client.get(CHATS_URL)).json()
    return next(item for item in items if item["chat_id"] == chat_id)


async def test_unread_counts_skip_own_messages_and_keep_author_less_ones(
    user, bob, signed_in_client, bob_client, add_message
):
    chat_id = await shared_room(signed_in_client, bob_client)
    for author_id in (user.id, user.id, user.id, bob.id, None):
        await add_message(chat_id, author_id)

    bob_item = await unread_of(bob_client, chat_id)
    alice_item = await unread_of(signed_in_client, chat_id)

    assert (bob_item["last_read_seq"], bob_item["unread_count"]) == (0, 4)
    assert (alice_item["last_read_seq"], alice_item["unread_count"]) == (0, 2)


async def test_a_deleted_message_stops_counting_as_unread(
    user, signed_in_client, bob_client, add_message
):
    chat_id = await shared_room(signed_in_client, bob_client)
    first = await add_message(chat_id, user.id)
    await add_message(chat_id, user.id)
    assert (await unread_of(bob_client, chat_id))["unread_count"] == 2

    response = await signed_in_client.delete(f"{CHATS_URL}{chat_id}/messages/{first}")

    assert response.status_code == 204
    assert (await unread_of(bob_client, chat_id))["unread_count"] == 1


async def test_unread_count_stops_at_the_cap(user, signed_in_client, bob_client, add_message):
    chat_id = await shared_room(signed_in_client, bob_client)
    for _ in range(UNREAD_CAP + 5):
        await add_message(chat_id, user.id)

    assert (await unread_of(bob_client, chat_id))["unread_count"] == UNREAD_CAP


async def test_a_multi_byte_message_counts_as_one_unread(
    user, signed_in_client, bob_client, add_message
):
    chat_id = await shared_room(signed_in_client, bob_client)
    await add_message(chat_id, user.id, "é" * 1536)

    assert (await unread_of(bob_client, chat_id))["unread_count"] == 1


async def test_a_member_who_joins_or_rejoins_starts_with_nothing_unread(
    user, signed_in_client, bob_client, add_message
):
    chat_id = await make_room(signed_in_client, "alpha")
    await add_message(chat_id, user.id)
    await add_message(chat_id, user.id)

    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    assert (await unread_of(bob_client, chat_id))["unread_count"] == 0

    await add_message(chat_id, user.id)
    assert (await unread_of(bob_client, chat_id))["unread_count"] == 1
    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")).status_code == 204
    await add_message(chat_id, user.id)
    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201

    item = await unread_of(bob_client, chat_id)
    assert (item["last_read_seq"], item["unread_count"]) == (4, 0)


async def test_members_carry_the_computed_owner_role(db, user, bob, signed_in_client, bob_client):
    alpha = await make_room(signed_in_client, "alpha")
    await bob_client.post(f"{ROOMS_URL}{alpha}/join")

    response = await signed_in_client.get(f"{CHATS_URL}{alpha}/members")

    assert response.status_code == 200
    members = {member["username"]: member for member in response.json()}
    assert set(members) == {"alice", "bob"}
    assert members["alice"]["role"] == "owner"
    assert members["alice"]["user_id"] == user.id
    assert members["bob"]["role"] == "member"
    assert members["bob"]["user_id"] == bob.id
    assert all(member["chat_id"] == alpha and member["joined_at"] for member in members.values())


async def test_a_room_with_only_its_owner_lists_one_member(signed_in_client):
    alpha = await make_room(signed_in_client, "alpha")

    response = await signed_in_client.get(f"{CHATS_URL}{alpha}/members")

    assert [member["role"] for member in response.json()] == ["owner"]


async def test_members_of_a_chat_the_caller_is_not_in_answers_403(signed_in_client, bob_client):
    alpha = await make_room(signed_in_client, "alpha")

    response = await bob_client.get(f"{CHATS_URL}{alpha}/members")

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_members_of_an_unknown_chat_answers_404(signed_in_client):
    response = await signed_in_client.get(f"{CHATS_URL}999999/members")

    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


@pytest.mark.parametrize("url", [CHATS_URL, f"{CHATS_URL}1/members"])
async def test_both_endpoints_answer_401_without_a_cookie(client, url):
    assert (await client.get(url)).status_code == 401


def dialog_row(chat_id: int, partner, *, can_post: bool = True, unread_count: int = 0) -> dict:
    return {
        "chat_id": chat_id,
        "kind": "dm",
        "room": None,
        "partner_id": partner.id if partner else None,
        "partner": {"id": partner.id, "username": partner.username} if partner else None,
        "can_post": can_post,
        "last_read_seq": 0,
        "unread_count": unread_count,
    }


async def test_a_dialog_row_names_the_partner_and_is_writable_for_both_friends(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob)
    assert await unread_of(bob_client, chat_id) == dialog_row(chat_id, user)


async def test_a_dialog_row_counts_only_the_partners_unread_messages(
    db, user, bob, signed_in_client, bob_client, add_message
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    await add_message(chat_id, bob.id)
    await add_message(chat_id, bob.id)

    assert (await unread_of(signed_in_client, chat_id))["unread_count"] == 2
    assert (await unread_of(bob_client, chat_id))["unread_count"] == 0


async def test_an_unfriend_turns_can_post_off_for_both_and_keeps_the_partner(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    await friendship_repository.remove(db, id=(min(user.id, bob.id), max(user.id, bob.id)))

    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob, can_post=False)
    assert await unread_of(bob_client, chat_id) == dialog_row(chat_id, user, can_post=False)


@pytest.mark.parametrize("banner", ["alice", "bob"])
async def test_a_ban_in_either_direction_turns_can_post_off_for_both(
    db, user, bob, signed_in_client, bob_client, banner
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    banner_user, banned_user = (user, bob) if banner == "alice" else (bob, user)

    await user_ban_repository.create(
        db, obj_in={"banner_id": banner_user.id, "banned_id": banned_user.id}
    )

    assert (await unread_of(signed_in_client, chat_id))["can_post"] is False
    assert (await unread_of(bob_client, chat_id))["can_post"] is False


async def test_friends_again_after_an_unfriend_make_the_dialog_writable_again(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    await friendship_repository.remove(db, id=(min(user.id, bob.id), max(user.id, bob.id)))
    await friendship_repository.create(db, obj_in=ordered(user, bob))

    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob)


async def test_a_dialog_whose_partner_is_gone_has_no_partner_and_cannot_be_posted_to(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    await db.execute(
        text("DELETE FROM chat_members WHERE chat_id = :chat_id AND user_id = :user_id"),
        {"chat_id": chat_id, "user_id": bob.id},
    )

    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, None, can_post=False)
    assert all(item["chat_id"] != chat_id for item in (await bob_client.get(CHATS_URL)).json())


async def test_every_row_is_one_variant(db, user, bob, signed_in_client, bob_client):
    await make_room(signed_in_client, "alpha")
    await befriend(db, signed_in_client, bob_client, user, bob)

    items = (await signed_in_client.get(CHATS_URL)).json()

    assert {item["kind"] for item in items} == {"room", "dm"}
    for item in items:
        if item["kind"] == "room":
            assert item["room"] is not None
            assert (item["partner_id"], item["partner"]) == (None, None)
        else:
            assert item["room"] is None
