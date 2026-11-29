import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from app.repositories.chat import chat_repository
from app.repositories.friend_request import friend_request_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user import user_repository


def ordered(a, b) -> dict[str, int]:
    low, high = sorted((a.id, b.id))
    return {"user_low": low, "user_high": high}


async def insert(db, row) -> None:
    async with db.begin_nested():
        db.add(row)
        await db.flush()


async def refused_by(db, row) -> str:
    with pytest.raises(IntegrityError) as exc:
        await insert(db, row)
    return exc.value.orig.diag.constraint_name


async def count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def make_dialog(db) -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "dm"})
    return chat.id


async def test_a_friendship_out_of_order_is_refused(db, user, bob):
    low, high = sorted((user.id, bob.id))

    assert await refused_by(db, Friendship(user_low=high, user_high=low)) == "ck_friendships_order"


async def test_an_ordered_friendship_is_stored_once(db, user, bob):
    await insert(db, Friendship(**ordered(user, bob)))

    assert await refused_by(db, Friendship(**ordered(user, bob))) == "pk_friendships"


async def test_a_ban_on_yourself_is_refused(db, user):
    assert await refused_by(db, UserBan(banner_id=user.id, banned_id=user.id)) == (
        "ck_user_bans_not_self"
    )


async def test_a_ban_is_directed_and_stored_once_per_direction(db, user, bob):
    await insert(db, UserBan(banner_id=user.id, banned_id=bob.id))
    await insert(db, UserBan(banner_id=bob.id, banned_id=user.id))

    assert await refused_by(db, UserBan(banner_id=user.id, banned_id=bob.id)) == "pk_user_bans"
    assert await count(db, UserBan) == 2


async def test_a_dialog_pair_out_of_order_is_refused(db, user, bob):
    chat_id = await make_dialog(db)
    low, high = sorted((user.id, bob.id))

    assert (
        await refused_by(db, DmPair(user_low=high, user_high=low, chat_id=chat_id))
        == "ck_dm_pairs_order"
    )


async def test_two_pairs_cannot_share_one_dialog(db, user, bob, carol):
    chat_id = await make_dialog(db)
    await insert(db, DmPair(**ordered(user, bob), chat_id=chat_id))

    assert (
        await refused_by(db, DmPair(**ordered(user, carol), chat_id=chat_id))
        == "uq_dm_pairs_chat_id"
    )


async def test_one_pair_has_one_dialog(db, user, bob):
    await insert(db, DmPair(**ordered(user, bob), chat_id=await make_dialog(db)))

    assert (
        await refused_by(db, DmPair(**ordered(user, bob), chat_id=await make_dialog(db)))
        == "pk_dm_pairs"
    )


async def test_a_crossing_friend_request_is_refused_by_the_pair_constraint(db, user, bob):
    await friend_request_repository.create(db, obj_in={"sender": user, "recipient": bob})

    with pytest.raises(IntegrityError) as exc:
        async with db.begin_nested():
            await friend_request_repository.create(db, obj_in={"sender": bob, "recipient": user})

    assert exc.value.orig.diag.constraint_name == "uq_friend_requests_pair"


async def test_a_friend_request_to_yourself_is_refused(db, user):
    with pytest.raises(IntegrityError) as exc:
        async with db.begin_nested():
            await friend_request_repository.create(db, obj_in={"sender": user, "recipient": user})

    assert exc.value.orig.diag.constraint_name == "ck_friend_requests_not_self"


async def test_deleting_a_user_removes_every_row_that_names_them(db, user, bob, carol):
    await insert(db, Friendship(**ordered(user, bob)))
    await insert(db, Friendship(**ordered(user, carol)))
    await insert(db, UserBan(banner_id=bob.id, banned_id=user.id))
    await insert(db, UserBan(banner_id=user.id, banned_id=carol.id))
    await insert(db, DmPair(**ordered(user, bob), chat_id=await make_dialog(db)))
    await friend_request_repository.create(db, obj_in={"sender": bob, "recipient": carol})
    await friend_request_repository.create(db, obj_in={"sender": carol, "recipient": user})
    await db.commit()

    await user_repository.remove(db, id=bob.id)
    await db.commit()

    assert [row.user_high for row in await db.scalars(select(Friendship))] == [
        max(user.id, carol.id)
    ]
    assert [(b.banner_id, b.banned_id) for b in await db.scalars(select(UserBan))] == [
        (user.id, carol.id)
    ]
    assert await count(db, DmPair) == 0
    assert [r.sender_id for r in await db.scalars(select(FriendRequest))] == [carol.id]


async def test_deleting_the_dialog_chat_removes_its_pair(db, user, bob):
    chat_id = await make_dialog(db)
    await insert(db, DmPair(**ordered(user, bob), chat_id=chat_id))
    await db.commit()

    await chat_repository.remove(db, id=chat_id)
    await db.commit()

    assert await count(db, DmPair) == 0


@pytest.mark.parametrize("held_as_reversed", [False, True])
async def test_lock_pair_holds_one_lock_per_pair_whatever_the_argument_order(
    db, db_engine, user, bob, held_as_reversed
):
    low, high = sorted((user.id, bob.id))
    first, second = (high, low) if held_as_reversed else (low, high)

    await friendship_repository.lock_pair(db, user_a=first, user_b=second)

    async with db_engine.connect() as other:
        free = await other.scalar(
            text("SELECT pg_try_advisory_xact_lock(:low, :high)"), {"low": low, "high": high}
        )
    assert free is False
