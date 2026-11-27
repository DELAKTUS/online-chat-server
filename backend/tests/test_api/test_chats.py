import pytest

from app.repositories.chat_member import chat_member_repository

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
    assert [item["chat_id"] for item in bob_items] == [alpha]
    assert bob_items[0]["room"]["chat_id"] == alpha


async def test_chat_list_drops_a_room_the_caller_left(db, bob, signed_in_client, bob_client):
    alpha = await make_room(signed_in_client, "alpha")
    await bob_client.post(f"{ROOMS_URL}{alpha}/join")
    assert len((await bob_client.get(CHATS_URL)).json()) == 1

    await chat_member_repository.remove(db, id=(alpha, bob.id))

    assert (await bob_client.get(CHATS_URL)).json() == []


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
