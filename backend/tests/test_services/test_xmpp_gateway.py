import logging
import uuid

import pytest
from fastapi import HTTPException

from app.models.user import User
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.schemas.message import MessageCreate, MessageUpdate
from app.services.message import message_service
from app.services.xmpp_gateway import xmpp_bridge
from tests.test_api.test_friend_requests import dialog_id
from tests.test_policy import ban
from tests.test_services.test_xmpp_sync import befriend


@pytest.fixture
def bridged(monkeypatch):
    calls = []

    async def record(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(xmpp_bridge, "send_dialog_message", record)
    return calls


@pytest.fixture
async def dialog(db, user, bob):
    await befriend(db, user, bob)
    return await dialog_id(db, user, bob)


async def send(db, chat_id: int, sender: User, text: str = "hi", **fields):
    return await message_service.send(
        db,
        chat_id=chat_id,
        obj_in=MessageCreate(text=text, client_msg_id=uuid.uuid4(), **fields),
        user=sender,
    )


async def test_a_dialog_message_is_bridged_once_from_the_author_to_the_partner(
    db, user, bob, dialog, bridged
):
    await send(db, dialog, user, "hello bob")

    assert bridged == [{"author": "alice", "partner": "bob", "text": "hello bob"}]


async def test_the_partner_replying_is_bridged_the_other_way(db, user, bob, dialog, bridged):
    await send(db, dialog, bob, "hello alice")

    assert bridged == [{"author": "bob", "partner": "alice", "text": "hello alice"}]


async def test_an_attachment_is_bridged_as_a_placeholder_after_the_text(
    db, user, dialog, bridged
):
    attachment = await attachment_repository.create(
        db,
        obj_in={
            "chat_id": dialog,
            "uploader_id": user.id,
            "storage_key": uuid.uuid4(),
            "original_name": "notes.txt",
            "size": 5,
            "mime": "text/plain",
        },
    )
    await db.commit()

    await send(db, dialog, user, "see file", attachment_id=attachment.id)

    assert bridged[0]["text"] == "see file\n[attachment: notes.txt]"


async def test_an_attachment_without_text_is_bridged_as_the_placeholder_alone(
    db, user, dialog, bridged
):
    attachment = await attachment_repository.create(
        db,
        obj_in={
            "chat_id": dialog,
            "uploader_id": user.id,
            "storage_key": uuid.uuid4(),
            "original_name": "notes.txt",
            "size": 5,
            "mime": "text/plain",
        },
    )
    await db.commit()

    await send(db, dialog, user, "", attachment_id=attachment.id)

    assert bridged[0]["text"] == "[attachment: notes.txt]"


async def test_a_room_message_is_not_bridged(db, user, bridged):
    room = await chat_repository.create(db, obj_in={"kind": "room"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": room.id, "user_id": user.id, "role": "member"}
    )
    await db.commit()

    await send(db, room.id, user)

    assert bridged == []


async def test_a_reply_is_not_bridged(db, user, dialog, bridged):
    await send(db, dialog, user, "first")
    bridged.clear()

    await send(db, dialog, user, "answer", reply_to_seq=1)

    assert bridged == []


async def test_a_send_refused_by_policy_is_not_bridged(db, user, bob, dialog, bridged):
    await ban(db, bob, user)

    with pytest.raises(HTTPException) as raised:
        await send(db, dialog, user)

    assert raised.value.status_code == 403
    assert bridged == []


async def test_a_duplicate_client_msg_id_is_not_bridged_twice(db, user, dialog, bridged):
    payload = MessageCreate(text="once", client_msg_id=uuid.uuid4())
    await message_service.send(db, chat_id=dialog, obj_in=payload, user=user)

    with pytest.raises(HTTPException) as raised:
        await message_service.send(db, chat_id=dialog, obj_in=payload, user=user)

    assert raised.value.status_code == 409
    assert len(bridged) == 1


async def test_editing_and_deleting_are_not_bridged(db, user, dialog, bridged):
    message = await send(db, dialog, user, "first")
    bridged.clear()

    await message_service.edit_message(
        db, chat_id=dialog, seq=message.seq, obj_in=MessageUpdate(text="edited"), user=user
    )
    await message_service.delete_message(db, chat_id=dialog, seq=message.seq, user=user)

    assert bridged == []


class FakeComponent:
    def __init__(self, connected: bool = True) -> None:
        self.connected = connected
        self.sent: list[dict] = []

    def is_connected(self) -> bool:
        return self.connected

    def send_message(self, **kwargs) -> None:
        self.sent.append(kwargs)


async def test_the_gateway_sends_from_the_author_s_gateway_address_to_the_partner_login(
    monkeypatch,
):
    component = FakeComponent()
    monkeypatch.setattr(xmpp_bridge, "component", component)

    await xmpp_bridge.send_dialog_message(author="alice", partner="bob", text="hi")

    [sent] = component.sent
    assert str(sent["mto"]) == "bob@a.chat.test"
    assert sent["mfrom"] == "alice@gw.a.chat.test"
    assert (sent["mbody"], sent["mtype"]) == ("hi", "chat")
    assert not str(sent["mto"]).endswith("gw.a.chat.test")
    assert str(sent["mto"]) != sent["mfrom"]


@pytest.mark.parametrize("component", [None, FakeComponent(connected=False)])
async def test_a_gateway_that_is_not_connected_logs_a_warning_and_sends_nothing(
    monkeypatch, caplog, component
):
    monkeypatch.setattr(xmpp_bridge, "component", component)

    with caplog.at_level(logging.WARNING):
        await xmpp_bridge.send_dialog_message(author="alice", partner="bob", text="hi")

    assert "not bridged" in caplog.text
    if component is not None:
        assert component.sent == []


async def test_a_web_send_still_answers_201_when_the_gateway_is_not_connected(
    signed_in_client, bob, db, user, monkeypatch
):
    monkeypatch.setattr(xmpp_bridge, "component", None)
    await befriend(db, user, bob)
    chat_id = await dialog_id(db, user, bob)

    response = await signed_in_client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={"text": "still stored", "client_msg_id": str(uuid.uuid4())},
    )

    assert response.status_code == 201
