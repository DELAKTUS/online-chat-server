import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.friend_request import FriendRequest
from app.models.user import User
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.realtime.presence import presence
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friend_request import friend_request_repository
from app.repositories.friendship import friendship_repository
from app.schemas.events import FriendRequestCreated, FriendRequestDeleted, FriendshipCreated
from app.schemas.friend_request import FriendRequest as FriendRequestSchema
from app.schemas.friend_request import FriendRequestCreate, FriendRequestRef
from app.schemas.friendship import Friendship, FriendshipPartner
from app.schemas.presence import PresenceStatus
from app.services.user import user_service
from app.services.xmpp_client import xmpp_client

REQUEST_GONE = "This friend request no longer exists"


def publish_request_deleted(request_id: int, *user_ids: int) -> None:
    event = FriendRequestDeleted(friend_request=FriendRequestRef(id=request_id))
    for user_id in user_ids:
        hub.publish(f"user:{user_id}", event)


class FriendRequestService:
    async def send_write_step(
        self, db: AsyncSession, *, sender: User, recipient: User, text: str | None
    ) -> tuple[FriendRequest, AfterCommit]:
        request = await friend_request_repository.create(
            db, obj_in={"sender": sender, "recipient": recipient, "text": text}
        )
        event = FriendRequestCreated(friend_request=FriendRequestSchema.model_validate(request))

        async def after_commit() -> None:
            hub.publish(f"user:{request.sender_id}", event)
            hub.publish(f"user:{request.recipient_id}", event)

        return request, after_commit

    async def send(
        self, db: AsyncSession, *, sender: User, obj_in: FriendRequestCreate
    ) -> FriendRequest:
        recipient = await user_service.get_by_username(db, username=obj_in.username)
        username = recipient.username
        pair = {"user_a": sender.id, "user_b": recipient.id}
        await friendship_repository.lock_pair(db, **pair)
        if await policy.banned_either_way(db, **pair):
            raise HTTPException(
                status_code=403, detail="You cannot send a friend request to this user"
            )
        if await friendship_repository.exists_pair(db, **pair):
            raise HTTPException(status_code=409, detail=f"You are already friends with {username}")
        pending = await friend_request_repository.get_pair(db, **pair)
        if pending is not None:
            detail = (
                f"A friend request to {username} is already pending"
                if pending.sender_id == sender.id
                else f"{username} has already sent you a friend request"
            )
            raise HTTPException(status_code=409, detail=detail)
        try:
            request, after_commit = await self.send_write_step(
                db, sender=sender, recipient=recipient, text=obj_in.text
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if isinstance(exc.orig, psycopg.errors.ForeignKeyViolation):
                raise HTTPException(status_code=404, detail=f'No user named "{username}"') from None
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "uq_friend_requests_pair"
            ):
                raise HTTPException(
                    status_code=409, detail=f"A friend request to {username} is already pending"
                ) from exc
            raise
        await run_after_commit(after_commit)
        return request

    async def accept_write_step(
        self, db: AsyncSession, *, sender: User, recipient: User
    ) -> AfterCommit:
        sender_id, sender_name = sender.id, sender.username
        recipient_id, recipient_name = recipient.id, recipient.username
        pair = {"user_low": min(sender_id, recipient_id), "user_high": max(sender_id, recipient_id)}
        await friendship_repository.create(db, obj_in=pair)
        dialog = await dm_pair_repository.get(db, (pair["user_low"], pair["user_high"]))
        if dialog is None:
            chat = await chat_repository.create(db, obj_in={"kind": "dm"})
            chat_id = chat.id
            await dm_pair_repository.create(db, obj_in={**pair, "chat_id": chat_id})
            for user_id in (sender_id, recipient_id):
                await chat_member_repository.create(
                    db, obj_in={"chat_id": chat_id, "user_id": user_id, "role": "member"}
                )
        else:
            chat_id = dialog.chat_id
        sides = ((sender_id, recipient_id, recipient_name), (recipient_id, sender_id, sender_name))

        async def after_commit() -> None:
            topic = f"chat:{chat_id}"
            for user_id, _, _ in sides:
                hub.subscribe_user(user_id, topic)
                presence.hidden.get(user_id, set()).discard(topic)
            for user_id, _, _ in sides:
                async with hub.user_locks[user_id]:
                    presence.hidden.get(user_id, set()).discard(topic)
            for user_id, partner_id, partner_name in sides:
                partner = FriendshipPartner(
                    id=partner_id,
                    username=partner_name,
                    status=presence.published.get(partner_id, PresenceStatus.offline),
                )
                hub.publish(
                    f"user:{user_id}",
                    FriendshipCreated(friendship=Friendship(chat_id=chat_id, partner=partner)),
                )
            await run_after_commit(lambda: xmpp_client.add_roster_item(sender_name, recipient_name))
            await run_after_commit(lambda: xmpp_client.add_roster_item(recipient_name, sender_name))

        return after_commit

    async def accept(self, db: AsyncSession, *, request_id: int, user: User) -> None:
        recipient_id = user.id
        request = await friend_request_repository.get_loaded(db, request_id=request_id)
        if request is None or request.recipient_id != recipient_id:
            raise HTTPException(status_code=404, detail=REQUEST_GONE)
        sender = request.sender
        sender_id = sender.id
        pair = {"user_a": sender_id, "user_b": recipient_id}
        await friendship_repository.lock_pair(db, **pair)
        if await policy.banned_either_way(db, **pair):
            raise HTTPException(status_code=403, detail="You cannot accept this friend request")
        claimed = await friend_request_repository.claim(
            db, request_id=request_id, recipient_id=recipient_id
        )
        if claimed is None:
            raise HTTPException(status_code=404, detail=REQUEST_GONE)
        step_work = await self.accept_write_step(db, sender=sender, recipient=user)
        await db.commit()

        async def after_commit() -> None:
            await step_work()
            publish_request_deleted(request_id, sender_id, recipient_id)

        await run_after_commit(after_commit)

    async def delete(self, db: AsyncSession, *, request_id: int, user: User) -> None:
        row = await friend_request_repository.delete_for_participant(
            db, request_id=request_id, user_id=user.id
        )
        if row is None:
            raise HTTPException(status_code=404, detail=REQUEST_GONE)
        sender_id, recipient_id = row.sender_id, row.recipient_id
        await db.commit()

        async def after_commit() -> None:
            publish_request_deleted(request_id, sender_id, recipient_id)

        await run_after_commit(after_commit)

    async def list_for_user(self, db: AsyncSession, *, user: User) -> list[FriendRequest]:
        return await friend_request_repository.list_for_user(db, user_id=user.id)


friend_request_service = FriendRequestService()
