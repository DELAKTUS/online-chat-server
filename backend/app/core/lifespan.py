import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.base import SessionLocal
from app.realtime.presence import presence
from app.services.attachment import attachment_service

logger = logging.getLogger(__name__)


def log_sweep_exit(task: asyncio.Task[None]) -> None:
    if not task.cancelled() and (error := task.exception()):
        logger.error("Presence sweep stopped", exc_info=error)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    async with SessionLocal() as db:
        await attachment_service.sweep(db)
    sweep = asyncio.create_task(presence.run_sweeps(), name="presence-sweep")
    sweep.add_done_callback(log_sweep_exit)
    yield
    sweep.cancel()
    await asyncio.gather(sweep, return_exceptions=True)
