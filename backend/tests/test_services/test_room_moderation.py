import pytest

from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_room_bans import unban_url
from tests.test_api.test_room_membership import make_room
from tests.test_api.test_room_moderation import join_as, member_url
from tests.test_services.test_room import room_call


def affiliation_call(chat_id: int, affiliation: str):
    return room_call(
        "set_room_affiliation",
        chat_id,
        user="bob",
        host="a.chat.test",
        affiliation=affiliation,
    )


async def room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, visibility: str) -> int:
    chat_id = await make_room(signed_in_client, "general", visibility)
    if visibility == "public":
        await join_as(db, bob_client, chat_id, bob.id)
    else:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
        )
        await db.commit()
    xmpp_calls.reset_mock()
    return chat_id


@pytest.mark.parametrize("cause", ["banned", "removed"])
async def test_a_removal_from_a_public_room_makes_the_user_an_outcast(
    db, bob, signed_in_client, bob_client, xmpp_calls, cause
):
    chat_id = await room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, "public")

    response = await signed_in_client.delete(member_url(chat_id, bob.id, cause))

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == [affiliation_call(chat_id, "outcast")]


async def test_a_removal_from_a_private_room_makes_no_xmpp_call(
    db, bob, signed_in_client, bob_client, xmpp_calls
):
    chat_id = await room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, "private")

    response = await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == []


async def test_an_unban_in_a_public_room_sets_the_affiliation_back_to_none(
    db, bob, signed_in_client, bob_client, xmpp_calls
):
    chat_id = await room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, "public")
    await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))
    xmpp_calls.reset_mock()

    response = await signed_in_client.delete(unban_url(chat_id, bob.id))

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == [affiliation_call(chat_id, "none")]


async def test_an_unban_in_a_private_room_makes_no_xmpp_call(
    db, bob, signed_in_client, bob_client, xmpp_calls
):
    chat_id = await room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, "private")
    await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))
    xmpp_calls.reset_mock()

    response = await signed_in_client.delete(unban_url(chat_id, bob.id))

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == []


async def test_a_ban_and_an_unban_hold_when_every_xmpp_call_fails(
    db, bob, signed_in_client, bob_client, xmpp_calls
):
    chat_id = await room_with_bob(db, bob, bob_client, signed_in_client, xmpp_calls, "public")
    xmpp_calls.side_effect = XmppUnavailable("down")

    ban = await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))

    assert ban.status_code == 204
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is not None
    unban = await signed_in_client.delete(unban_url(chat_id, bob.id))
    assert unban.status_code == 204
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is None
