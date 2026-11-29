import asyncio
import logging

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import SessionLocal
from app.repositories.user import user_repository
from app.services.auth import auth_service

logger = logging.getLogger(__name__)


async def create_accounts(db: AsyncSession) -> None:
    created = 0
    for number in range(1, settings.LOADTEST_CLIENTS + 1):
        username = f"loadtest-a-{number:03d}"
        if await user_repository.get_by_username(db, username=username) is not None:
            continue
        try:
            await auth_service.create_user(
                db,
                email=f"{username}@chat.test",
                username=username,
                password=settings.LOADTEST_PASSWORD,
            )
        except HTTPException as exc:
            logger.error("Load-test account conflict: %s: %s", username, exc.detail)
            raise SystemExit(1) from exc
        await db.commit()
        created += 1
    logger.info(
        "Load-test accounts ready: %d on %s (created %d)",
        settings.LOADTEST_CLIENTS,
        settings.XMPP_DOMAIN,
        created,
    )


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    async with SessionLocal() as db:
        await create_accounts(db)


if __name__ == "__main__":
    asyncio.run(main())
