import pytest
import pytest_asyncio
from sqlalchemy import func, or_, select, text

from app.models.attachment import Attachment
from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.models.message import Message
from app.models.room_ban import RoomBan
from app.models.room_invitation import RoomInvitation
from app.models.user_ban import UserBan
from tests.test_api.test_chats import CHATS_URL
from tests.test_api.test_friend_requests import befriend, send_request
from tests.test_api.test_messages import MESSAGES_URL, payload
from tests.test_api.test_room_files import FILE_URL, send_with_file
from tests.test_api.test_room_invitations import invite_url
from tests.test_api.test_room_membership import ROOMS_URL, make_room
from tests.test_api.test_room_moderation import join_as, member_url
from tests.test_api.test_user_bans import BANS_URL
from tests.test_api.test_users import delete_account

AUTH_REGISTER_URL = "/api/v1/auth/register"
RANGE = {"Range": "bytes=0-1"}

FK_ACTIONS = [
    ("messages", "author_id", "n"),
    ("attachments", "uploader_id", "n"),
    ("room_bans", "banned_by", "n"),
    ("room_bans", "user_id", "c"),
    ("room_invitations", "inviter_id", "c"),
    ("room_invitations", "invitee_id", "c"),
    ("friendships", "user_low", "c"),
    ("friendships", "user_high", "c"),
    ("friend_requests", "sender_id", "c"),
    ("friend_requests", "recipient_id", "c"),
    ("user_bans", "banner_id", "c"),
    ("user_bans", "banned_id", "c"),
    ("dm_pairs", "user_low", "c"),
    ("dm_pairs", "user_high", "c"),
    ("chat_members", "user_id", "c"),
    ("sessions", "user_id", "c"),
    ("password_resets", "user_id", "c"),
    ("rooms", "owner_id", "a"),
]


@pytest.mark.parametrize(("table", "column", "action"), FK_ACTIONS)
async def test_the_user_foreign_key_has_the_on_delete_action_the_design_fixes(
    db, table, column, action
):
    found = await db.scalar(
        text(
            "SELECT c.confdeltype FROM pg_constraint c "
            "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey) "
            "WHERE c.contype = 'f' AND c.conrelid = to_regclass(:table) "
            "AND c.confrelid = to_regclass('users') AND a.attname = :column"
        ),
        {"table": table, "column": column},
    )

    assert found == action


async def count(db, model, *conditions) -> int:
    return await db.scalar(select(func.count()).select_from(model).where(*conditions))


class Aftermath:
    pass


@pytest_asyncio.fixture(loop_scope="session")
async def aftermath(
    db,
    user,
    bob,
    carol,
    dave,
    signed_in_client,
    bob_client,
    carol_client,
    dave_client,
    signed_in_user,
    upload,
):
    erin, _ = await signed_in_user("erin")
    after = Aftermath()
    after.alice_id = user.id
    after.keep = await make_room(bob_client, "keep")
    await join_as(db, signed_in_client, after.keep, user.id, "admin")
    await join_as(db, carol_client, after.keep, carol.id)
    await join_as(db, dave_client, after.keep, dave.id)
    after.attachment_id, after.message_seq = await send_with_file(
        signed_in_client, upload, after.keep, "notes.txt", b"hello", "text/plain"
    )
    unsent = await upload(signed_in_client, after.keep, name="draft.txt")
    after.unsent_id = unsent.json()["id"]
    assert (
        await signed_in_client.delete(member_url(after.keep, dave.id, "banned"))
    ).status_code == 204
    after.other = await make_room(carol_client, "other")
    await join_as(db, signed_in_client, after.other, user.id)
    assert (
        await carol_client.delete(member_url(after.other, user.id, "banned"))
    ).status_code == 204
    after.dialog = await befriend(db, signed_in_client, bob_client, user, bob)
    for client in (signed_in_client, bob_client):
        sent = await client.post(MESSAGES_URL.format(chat_id=after.dialog), json=payload("hi"))
        assert sent.status_code == 201
    await send_request(carol_client, "alice")
    assert (await signed_in_client.post(BANS_URL, json={"username": "erin"})).status_code == 201
    private = await make_room(carol_client, "c-priv", "private")
    invited = await carol_client.post(invite_url(private), json={"username": "alice"})
    assert invited.status_code == 201

    assert (await delete_account(signed_in_client)).status_code == 204
    return after


async def test_messages_and_files_stay_under_a_deleted_user(db, bob_client, upload_dir, aftermath):
    history = await bob_client.get(MESSAGES_URL.format(chat_id=aftermath.keep))
    kept = next(item for item in history.json()["items"] if item["seq"] == aftermath.message_seq)
    assert (kept["author_id"], kept["author"]) == (None, None)
    for attachment_id in (aftermath.attachment_id, aftermath.unsent_id):
        uploader = await db.scalar(
            select(Attachment.uploader_id).where(Attachment.id == attachment_id)
        )
        assert uploader is None
    served = await bob_client.get(FILE_URL.format(attachment_id=aftermath.attachment_id))
    assert (served.status_code, served.content) == (200, b"hello")
    assert await count(db, Attachment, Attachment.id == aftermath.unsent_id) == 1


async def test_bans_alice_issued_stay_in_force_and_bans_of_alice_go(
    db, bob_client, dave, aftermath
):
    listed = await bob_client.get(f"{ROOMS_URL}{aftermath.keep}/bans")
    assert [
        (item["user_id"], item["banned_by"], item["banned_by_user"])
        for item in listed.json()["items"]
    ] == [(dave.id, None, None)]
    lifted = await bob_client.delete(f"{ROOMS_URL}{aftermath.keep}/bans/{dave.id}")
    assert lifted.status_code == 204
    assert await count(db, RoomBan, RoomBan.user_id == aftermath.alice_id) == 0


async def test_a_dialog_survives_as_a_frozen_chat_until_the_second_participant_goes(
    db, bob, bob_client, aftermath
):
    dialog = aftermath.dialog
    assert await count(db, Chat, Chat.id == dialog) == 1
    assert await count(db, DmPair, DmPair.chat_id == dialog) == 0
    assert await count(db, ChatMember, ChatMember.chat_id == dialog) == 1
    authors = sorted(
        str(author)
        for author in await db.scalars(select(Message.author_id).where(Message.chat_id == dialog))
    )
    assert authors == sorted([str(bob.id), "None"])
    row = next(
        item for item in (await bob_client.get(CHATS_URL)).json() if item["chat_id"] == dialog
    )
    assert (row["partner_id"], row["partner"], row["can_post"]) == (None, None, False)

    assert (await delete_account(bob_client)).status_code == 204

    assert await count(db, Chat, Chat.id == dialog) == 1
    assert await count(db, ChatMember, ChatMember.chat_id == dialog) == 0
    assert await count(db, Message, Message.chat_id == dialog) == 2


async def test_no_friendship_request_user_ban_or_invitation_names_alice(db, aftermath):
    alice = aftermath.alice_id
    for model, columns in (
        (Friendship, (Friendship.user_low, Friendship.user_high)),
        (FriendRequest, (FriendRequest.sender_id, FriendRequest.recipient_id)),
        (UserBan, (UserBan.banner_id, UserBan.banned_id)),
        (RoomInvitation, (RoomInvitation.inviter_id, RoomInvitation.invitee_id)),
    ):
        assert await count(db, model, or_(*(column == alice for column in columns))) == 0


async def test_the_email_of_a_deleted_user_can_register_again(client, aftermath):
    response = await client.post(
        AUTH_REGISTER_URL,
        json={
            "email": "alice@example.com",
            "username": "alice-again",
            "password": "correct-horse-battery",
        },
    )

    assert response.status_code == 201


async def test_a_second_session_of_a_deleted_user_loses_file_downloads_but_a_member_keeps_them(
    db, user, bob_client, signed_in_client, other_client, upload
):
    chat_id = await make_room(bob_client, "files")
    await join_as(db, signed_in_client, chat_id, user.id)
    attachment_id, _ = await send_with_file(
        signed_in_client, upload, chat_id, "notes.txt", b"hello", "text/plain"
    )
    url = FILE_URL.format(attachment_id=attachment_id)
    assert (await other_client.get(url, headers=RANGE)).status_code == 206

    assert (await delete_account(signed_in_client)).status_code == 204

    assert (await other_client.get(url, headers=RANGE)).status_code == 401
    assert (await other_client.get(url)).status_code == 401
    served = await bob_client.get(url, headers=RANGE)
    assert (served.status_code, served.content) == (206, b"he")
