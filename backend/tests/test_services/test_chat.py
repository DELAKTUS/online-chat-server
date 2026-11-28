import pytest

from app.realtime.hub import hub
from app.repositories.chat_member import UNREAD_CAP
from app.schemas.events import ReadState, ReadStateUpdated
from app.services.chat import chat_service
from tests.test_realtime.test_typing import room_with


@pytest.fixture
def published(monkeypatch):
    events: list[tuple[str, ReadStateUpdated]] = []
    monkeypatch.setattr(hub, "publish", lambda topic, event: events.append((topic, event)))
    return events


def read_state(chat_id: int, last_read_seq: int, unread_count: int) -> ReadStateUpdated:
    return ReadStateUpdated(
        read_state=ReadState(
            chat_id=chat_id, last_read_seq=last_read_seq, unread_count=unread_count
        )
    )


async def test_the_count_is_taken_after_the_cursor_moved(db, user, bob, published, add_message):
    chat_id = await room_with(db, user, bob)
    for _ in range(5):
        await add_message(chat_id, bob.id)

    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=3)

    assert published == [(f"user:{user.id}", read_state(chat_id, 3, 2))]


async def test_own_messages_are_not_unread_and_author_less_ones_are(
    db, user, bob, published, add_message
):
    chat_id = await room_with(db, user, bob)
    for author_id in (bob.id, user.id, None, bob.id):
        await add_message(chat_id, author_id)

    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=1)

    assert published == [(f"user:{user.id}", read_state(chat_id, 1, 2))]


async def test_the_count_stops_at_the_cap(db, user, bob, published, add_message):
    chat_id = await room_with(db, user, bob)
    for _ in range(UNREAD_CAP + 20):
        await add_message(chat_id, bob.id)

    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=1)

    assert published == [(f"user:{user.id}", read_state(chat_id, 1, UNREAD_CAP))]


async def test_a_read_that_does_not_move_the_cursor_publishes_nothing(
    db, user, bob, published, add_message
):
    chat_id = await room_with(db, user, bob)
    await add_message(chat_id, bob.id)
    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=1)
    published.clear()

    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=1)

    assert published == []


async def test_a_non_member_read_publishes_nothing(db, user, bob, published, add_message):
    chat_id = await room_with(db, user)
    await add_message(chat_id, None)

    await chat_service.mark_read(db, user_id=bob.id, chat_id=chat_id, seq=1)

    assert published == []


async def test_the_event_is_published_only_after_the_commit(
    db, user, bob, monkeypatch, add_message
):
    chat_id = await room_with(db, user, bob)
    await add_message(chat_id, bob.id)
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

    await chat_service.mark_read(db, user_id=user.id, chat_id=chat_id, seq=1)

    assert calls == ["commit", "publish"]
