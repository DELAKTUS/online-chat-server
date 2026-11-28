import pytest
import pytest_asyncio

from app.core.security import password_hash
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.user import user_repository
from tests.test_api.test_room_membership import ROOMS_URL, make_room, next_event, open_socket
from tests.test_api.test_room_moderation import NOT_ADMIN_TEXT, join_as, member_url

OWNER_KEEPS_TEXT = "The owner cannot lose admin rights"
SELF_TEXT = "You cannot remove your own admin rights"


def role_url(chat_id: int, user_id: int) -> str:
    return f"{ROOMS_URL}{chat_id}/members/{user_id}"


async def set_role(client, chat_id: int, user_id: int, role: str):
    return await client.patch(role_url(chat_id, user_id), json={"role": role})


@pytest_asyncio.fixture(loop_scope="session")
async def erin(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "erin@example.com",
            "username": "erin",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


async def test_the_owner_makes_a_member_admin_and_every_socket_of_the_room_learns_it(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, chat_id, carol.id)
    sockets = [
        await open_socket(ws_connect, http) for http in (signed_in_client, bob_client, carol_client)
    ]

    response = await set_role(signed_in_client, chat_id, bob.id, "admin")

    assert response.status_code == 200
    row = response.json()
    assert set(row) == {"chat_id", "user_id", "username", "role", "joined_at"}
    assert (row["chat_id"], row["user_id"], row["username"], row["role"]) == (
        chat_id,
        bob.id,
        "bob",
        "admin",
    )
    for socket in sockets:
        assert await next_event(socket) == {"type": "member.updated", "member": row}
        await socket.disconnect()
    assert (await chat_member_repository.get(db, (chat_id, bob.id))).role == "admin"


async def test_removing_admin_rights_answers_the_member_row_with_role_member(
    db, bob, signed_in_client, bob_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id, "admin")
    socket = await open_socket(ws_connect, bob_client)

    response = await set_role(signed_in_client, chat_id, bob.id, "member")

    assert response.status_code == 200
    assert response.json()["role"] == "member"
    assert await next_event(socket) == {"type": "member.updated", "member": response.json()}
    assert (await chat_member_repository.get(db, (chat_id, bob.id))).role == "member"
    await socket.disconnect()


async def test_a_non_owner_admin_grants_and_removes_admin_rights(
    db, bob, dave, signed_in_client, bob_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await join_as(db, bob_client, chat_id, bob.id)

    granted = await set_role(dave_client, chat_id, bob.id, "admin")
    removed = await set_role(dave_client, chat_id, bob.id, "member")

    assert (granted.status_code, granted.json()["role"]) == (200, "admin")
    assert (removed.status_code, removed.json()["role"]) == (200, "member")


async def test_a_non_owner_admin_demotes_another_admin_and_then_removes_them(
    db, bob, dave, signed_in_client, bob_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await join_as(db, bob_client, chat_id, bob.id, "admin")

    demoted = await set_role(dave_client, chat_id, bob.id, "member")
    removed = await dave_client.delete(member_url(chat_id, bob.id, "removed"))

    assert demoted.status_code == 200
    assert removed.status_code == 204
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None


async def test_the_owner_never_loses_admin_rights_and_an_admin_never_removes_their_own(
    db, user, dave, signed_in_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")

    for client, target_id, text in (
        (signed_in_client, user.id, OWNER_KEEPS_TEXT),
        (dave_client, user.id, OWNER_KEEPS_TEXT),
        (dave_client, dave.id, SELF_TEXT),
    ):
        response = await set_role(client, chat_id, target_id, "member")

        assert response.status_code == 403
        assert response.json()["detail"] == text
    assert (await chat_member_repository.get(db, (chat_id, user.id))).role == "admin"
    assert (await chat_member_repository.get(db, (chat_id, dave.id))).role == "admin"


async def test_granting_to_an_admin_or_the_owner_answers_409(
    db, user, dave, signed_in_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")

    for target_id, name in ((user.id, "alice"), (dave.id, "dave")):
        response = await set_role(signed_in_client, chat_id, target_id, "admin")

        assert response.status_code == 409
        assert response.json()["detail"] == f"{name} is already an admin"


async def test_removing_rights_from_a_plain_member_answers_409(
    db, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)

    response = await set_role(signed_in_client, chat_id, bob.id, "member")

    assert response.status_code == 409
    assert response.json()["detail"] == "bob is not an admin"


async def test_a_repeated_grant_or_removal_answers_409_and_publishes_nothing(
    db, bob, signed_in_client, bob_client, monkeypatch
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    topics: list[str] = []
    publish = hub.publish
    monkeypatch.setattr(
        hub, "publish", lambda topic, event: (topics.append(event.type), publish(topic, event))
    )

    first_grant = await set_role(signed_in_client, chat_id, bob.id, "admin")
    second_grant = await set_role(signed_in_client, chat_id, bob.id, "admin")
    first_removal = await set_role(signed_in_client, chat_id, bob.id, "member")
    second_removal = await set_role(signed_in_client, chat_id, bob.id, "member")

    assert [r.status_code for r in (first_grant, second_grant, first_removal, second_removal)] == [
        200,
        409,
        200,
        409,
    ]
    assert second_grant.json()["detail"] == "bob is already an admin"
    assert second_removal.json()["detail"] == "bob is not an admin"
    assert topics == ["member.updated", "member.updated"]


async def test_the_role_change_is_published_only_after_the_commit(
    db, bob, signed_in_client, bob_client, monkeypatch
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    calls: list[str] = []
    commit, publish = db.commit, hub.publish

    async def spy_commit() -> None:
        calls.append("commit")
        await commit()

    def spy_publish(topic, event) -> None:
        calls.append("publish")
        publish(topic, event)

    monkeypatch.setattr(db, "commit", spy_commit)
    monkeypatch.setattr(hub, "publish", spy_publish)

    response = await set_role(signed_in_client, chat_id, bob.id, "admin")

    assert response.status_code == 200
    assert calls == ["commit", "publish"]


async def test_a_plain_member_and_an_admin_of_another_room_cannot_change_roles(
    db, bob, carol, dave, signed_in_client, bob_client, carol_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await make_room(dave_client, "elsewhere")
    await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, chat_id, carol.id)

    for client in (bob_client, dave_client):
        response = await set_role(client, chat_id, carol.id, "admin")

        assert response.status_code == 403
        assert response.json()["detail"] == NOT_ADMIN_TEXT
    assert (await chat_member_repository.get(db, (chat_id, carol.id))).role == "member"


async def test_an_unknown_user_a_non_member_and_a_missing_room_answer_404(
    db, erin, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")
    dialog = await chat_repository.create(db, obj_in={"kind": "dm"})
    dialog_id = dialog.id
    await db.commit()

    unknown = await set_role(signed_in_client, chat_id, 999999, "admin")
    stranger = await set_role(signed_in_client, chat_id, erin.id, "admin")

    assert (unknown.status_code, unknown.json()["detail"]) == (404, "User not found")
    assert (stranger.status_code, stranger.json()["detail"]) == (
        404,
        "erin is not a member of this room",
    )
    for missing_id in (999999, dialog_id):
        missing = await set_role(signed_in_client, missing_id, erin.id, "admin")

        assert (missing.status_code, missing.json()["detail"]) == (404, "Room not found")


@pytest.mark.parametrize("role", ["owner", "root", ""])
async def test_a_role_outside_admin_and_member_answers_422(
    db, bob, signed_in_client, bob_client, role
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)

    response = await set_role(signed_in_client, chat_id, bob.id, role)

    assert response.status_code == 422
    assert (await chat_member_repository.get(db, (chat_id, bob.id))).role == "member"


async def test_changing_a_role_without_a_cookie_answers_401(client):
    response = await set_role(client, 1, 2, "admin")

    assert response.status_code == 401
