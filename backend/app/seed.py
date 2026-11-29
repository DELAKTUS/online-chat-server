import asyncio
import logging

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import SessionLocal
from app.realtime.hub import run_after_commit
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository
from app.repositories.room import room_repository
from app.schemas.room import RoomCreate, RoomVisibility
from app.services.auth import auth_service
from app.services.friend_request import friend_request_service
from app.services.room import room_service

logger = logging.getLogger(__name__)

DEMO_USERS = ("alice", "bob", "carol", "dave", "eve")
DEMO_PASSWORD = "demo-pass"
DEMO_MESSAGES = 10500
ROOM_NAME = "general"


def log_logins() -> None:
    for name in DEMO_USERS:
        logger.info("%s@chat.test / %s", name, DEMO_PASSWORD)


async def seed(db: AsyncSession) -> None:
    existing = await room_repository.get_by_name(db, name=ROOM_NAME)
    if existing is not None:
        if (existing.owner.username, existing.owner.email) == ("carol", "carol@chat.test"):
            logger.info("Demo data already present")
            log_logins()
            return
        logger.error("Demo data conflict: room %s already exists", ROOM_NAME)
        raise SystemExit(1)
    users = {}
    for name in DEMO_USERS:
        try:
            users[name] = await auth_service.create_user(
                db, email=f"{name}@chat.test", username=name, password=DEMO_PASSWORD
            )
        except HTTPException as exc:
            logger.error("Demo data conflict: %s: %s", name, exc.detail)
            raise SystemExit(1) from exc
    carol = users["carol"]
    room, create_after_commit = await room_service.create_write_step(
        db,
        obj_in=RoomCreate(
            name=ROOM_NAME,
            description="Demo room with a year of history",
            visibility=RoomVisibility.public,
        ),
        user=carol,
    )
    await message_repository.insert_demo_series(
        db,
        chat_id=room.chat_id,
        author_ids=[user.id for user in users.values()],
        count=DEMO_MESSAGES,
    )
    await chat_repository.set_last_seq(db, chat_id=room.chat_id, seq=DEMO_MESSAGES)
    for name in DEMO_USERS:
        if name != "carol":
            await room_service.join_write_step(db, chat_id=room.chat_id, user=users[name])
    await chat_member_repository.advance_read_cursor(
        db, chat_id=room.chat_id, user_id=carol.id, seq=DEMO_MESSAGES
    )
    await friend_request_service.send_write_step(
        db, sender=users["bob"], recipient=users["alice"], text=None
    )
    await db.commit()
    await run_after_commit(create_after_commit)
    logger.info("Demo data created")
    log_logins()


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    async with SessionLocal() as db:
        await seed(db)


if __name__ == "__main__":
    asyncio.run(main())
