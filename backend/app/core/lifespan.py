import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.db.base import SessionLocal
from app.realtime.presence import presence
from app.services.attachment import attachment_service
from app.services.auth import auth_service
from app.services.xmpp_gateway import xmpp_bridge
from app.services.xmpp_inbound import deliver_jabber_message
from app.services.xmpp_sync import xmpp_sync

logger = logging.getLogger(__name__)


def log_worker_exit(task: asyncio.Task[None]) -> None:
    if not task.cancelled() and (error := task.exception()):
        logger.error("Worker %s stopped", task.get_name(), exc_info=error)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    async with SessionLocal() as db:
        await attachment_service.sweep(db)
        await auth_service.ensure_site_admin(db)
    sweep = asyncio.create_task(presence.run_sweeps(), name="presence-sweep")
    sweep.add_done_callback(log_worker_exit)
    reconcile = asyncio.create_task(xmpp_sync.run(), name="xmpp-reconcile")
    reconcile.add_done_callback(log_worker_exit)
    if settings.XMPP_API_ENABLED:
        xmpp_bridge.start(on_message=deliver_jabber_message)
    yield
    await xmpp_bridge.stop()
    sweep.cancel()
    reconcile.cancel()
    await asyncio.gather(sweep, reconcile, return_exceptions=True)
