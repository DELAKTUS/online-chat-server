import asyncio
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat
from app.models.dm_pair import DmPair
from app.models.friendship import Friendship
from app.models.user import User
from app.models.user_ban import UserBan
from app.repositories.friend_request import friend_request_repository
from app.repositories.user import user_repository
from app.schemas.user_ban import UserBanCreate
from app.services.chat import chat_service
from app.services.friend_request import friend_request_service
from app.services.user_ban import user_ban_service


def new_session(engine) -> AsyncSession:
    return AsyncSession(engine, expire_on_commit=False, autoflush=False)


async def test_accept_and_ban_of_one_pair_never_leave_a_friendship_beside_the_ban(db_engine):
    suffix = uuid4().hex[:8]
    sender_name = f"pl-sender-{suffix}"
    reached, gate = asyncio.Event(), asyncio.Event()
    async with new_session(db_engine) as seed:
        sender, recipient = [
            await user_repository.create(
                seed,
                obj_in={"email": f"{name}@example.com", "username": name, "password_hash": "x"},
            )
            for name in (sender_name, f"pl-recipient-{suffix}")
        ]
        request = await friend_request_repository.create(
            seed, obj_in={"sender": sender, "recipient": recipient, "text": None}
        )
        await seed.commit()
        sender_id, recipient_id, request_id = sender.id, recipient.id, request.id
    try:
        async with new_session(db_engine) as session_a, new_session(db_engine) as session_b:
            accepting = await session_a.get(User, recipient_id)
            banning = await session_b.get(User, recipient_id)
            commit = session_a.commit

            async def held_commit() -> None:
                reached.set()
                await gate.wait()
                await commit()

            session_a.commit = held_commit
            accept = asyncio.create_task(
                friend_request_service.accept(session_a, request_id=request_id, user=accepting)
            )
            ban = asyncio.create_task(asyncio.sleep(0))
            try:
                await asyncio.wait_for(reached.wait(), 5)
                ban = asyncio.create_task(
                    user_ban_service.ban(
                        session_b, banner=banning, obj_in=UserBanCreate(username=sender_name)
                    )
                )
                await asyncio.sleep(0.3)
                assert not ban.done()
            finally:
                gate.set()
                await asyncio.wait_for(asyncio.gather(accept, ban, return_exceptions=True), 5)
            accept.result()
            ban.result()
        async with new_session(db_engine) as check:
            pair = (Friendship.user_low == min(sender_id, recipient_id)) & (
                Friendship.user_high == max(sender_id, recipient_id)
            )
            bans = await check.scalar(
                select(func.count()).select_from(UserBan).where(UserBan.banner_id == recipient_id)
            )
            friendships = await check.scalar(
                select(func.count()).select_from(Friendship).where(pair)
            )
            dialogs = await chat_service.list_for_user(check, user_id=recipient_id)
        assert (bans, friendships) == (1, 0)
        assert [(row[4].id, row[5]) for row in dialogs] == [(sender_id, False)]
    finally:
        async with new_session(db_engine) as cleanup:
            chat_id = await cleanup.scalar(
                select(DmPair.chat_id).where(
                    DmPair.user_low == min(sender_id, recipient_id),
                    DmPair.user_high == max(sender_id, recipient_id),
                )
            )
            await cleanup.execute(delete(User).where(User.id.in_([sender_id, recipient_id])))
            if chat_id is not None:
                await cleanup.execute(delete(Chat).where(Chat.id == chat_id))
            await cleanup.commit()
