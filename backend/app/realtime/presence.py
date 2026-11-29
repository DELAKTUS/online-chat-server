import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.core.config import settings
from app.realtime.hub import Connection, Hub, hub
from app.schemas.events import PresenceChanged
from app.schemas.presence import PresenceStatus, UserPresence

logger = logging.getLogger(__name__)


@dataclass
class TabState:
    opened_at: float
    last_activity: float | None = None


class PresenceTracker:
    def __init__(self, hub: Hub, now: Callable[[], float] = time.monotonic) -> None:
        self.hub = hub
        self.now = now
        self.tabs: dict[int, dict[Connection, TabState]] = {}
        self.published: dict[int, PresenceStatus] = {}
        self.last_topics: dict[int, set[str]] = {}
        self.pending_offline: dict[int, asyncio.TimerHandle] = {}
        self.hidden: dict[int, set[str]] = {}

    def opened(self, connection: Connection) -> None:
        user_id = connection.user_id
        if handle := self.pending_offline.pop(user_id, None):
            handle.cancel()
        self.last_topics.pop(user_id, None)
        self.tabs.setdefault(user_id, {})[connection] = TabState(opened_at=self.now())

    def activity(self, connection: Connection, idle_ms: int) -> None:
        tab = self.tabs.get(connection.user_id, {}).get(connection)
        if tab is None:
            return
        idle = min(max(idle_ms, 0), (settings.PRESENCE_IDLE_SECONDS + 1) * 1000)
        at = self.now() - idle / 1000
        tab.last_activity = at if tab.last_activity is None else max(tab.last_activity, at)
        self._emit_if_changed(connection.user_id)

    def closed(self, connection: Connection) -> None:
        user_id = connection.user_id
        tabs = self.tabs.get(user_id)
        if tabs is None or connection not in tabs:
            return
        del tabs[connection]
        if tabs:
            self._emit_if_changed(user_id)
            return
        del self.tabs[user_id]
        self.last_topics[user_id] = set(connection.topics)
        self.pending_offline[user_id] = asyncio.get_running_loop().call_later(
            settings.PRESENCE_OFFLINE_GRACE_SECONDS, self._settle_offline, user_id
        )

    def status(self, user_id: int) -> PresenceStatus:
        counted = [
            tab.last_activity
            for tab in self.tabs.get(user_id, {}).values()
            if tab.last_activity is not None
        ]
        if not counted:
            return PresenceStatus.offline
        if any(self.now() - last <= settings.PRESENCE_IDLE_SECONDS for last in counted):
            return PresenceStatus.online
        return PresenceStatus.afk

    def topics_of(self, user_id: int) -> set[str]:
        tabs = self.tabs.get(user_id)
        if not tabs:
            return self.last_topics.get(user_id, set())
        return set().union(*(connection.topics for connection in tabs))

    def sweep(self) -> None:
        for tabs in self.tabs.values():
            for tab in tabs.values():
                if (
                    tab.last_activity is None
                    and self.now() - tab.opened_at >= settings.PRESENCE_FIRST_ACTIVITY_SECONDS
                ):
                    tab.last_activity = float("-inf")
        for user_id in list(self.tabs):
            self._emit_if_changed(user_id)

    async def run_sweeps(self) -> None:
        while True:
            await asyncio.sleep(settings.PRESENCE_SWEEP_SECONDS)
            try:
                self.sweep()
            except Exception:
                logger.exception("Presence sweep failed")

    def _publish(self, user_id: int, status: PresenceStatus) -> None:
        self.hub.publish_union(
            self.topics_of(user_id) - self.hidden.get(user_id, set()),
            PresenceChanged(presence=UserPresence(user_id=user_id, status=status)),
        )

    def _emit_if_changed(self, user_id: int) -> None:
        status = self.status(user_id)
        if status is PresenceStatus.offline:
            return
        if status != self.published.get(user_id, PresenceStatus.offline):
            self._publish(user_id, status)
            self.published[user_id] = status

    def _settle_offline(self, user_id: int) -> None:
        self.pending_offline.pop(user_id, None)
        if user_id in self.tabs:
            return
        if self.published.pop(user_id, None) is not None:
            self._publish(user_id, PresenceStatus.offline)
        self.last_topics.pop(user_id, None)


presence = PresenceTracker(hub)
