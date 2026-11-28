import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable

from fastapi import WebSocket, WebSocketDisconnect

from app.schemas.events import (
    MemberLeft,
    MemberRef,
    MembershipRef,
    MembershipRevoked,
    ServerEvent,
    server_event_adapter,
)
from app.schemas.member import MembershipCause

logger = logging.getLogger(__name__)

AfterCommit = Callable[[], Awaitable[None]]


class Connection:
    def __init__(self, websocket: WebSocket, *, user_id: int, session_id: int) -> None:
        self.websocket = websocket
        self.user_id = user_id
        self.session_id = session_id
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)
        self.topics: set[str] = set()
        self.writer: asyncio.Task[None] | None = None
        self.closing = False

    async def write_loop(self) -> None:
        try:
            while True:
                await self.websocket.send_text(await self.queue.get())
        except (RuntimeError, WebSocketDisconnect):
            return

    async def send_close(self, code: int) -> None:
        try:
            await self.websocket.close(code)
        except (RuntimeError, WebSocketDisconnect):
            return


class Hub:
    def __init__(self) -> None:
        self.topics: defaultdict[str, set[Connection]] = defaultdict(set)
        self.sessions: defaultdict[int, set[Connection]] = defaultdict(set)
        self.user_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.closers: set[asyncio.Task[None]] = set()
        self.typing_relayed: dict[tuple[int, int], float] = {}

    def subscribe(self, connection: Connection, topic: str) -> None:
        self.topics[topic].add(connection)
        connection.topics.add(topic)

    def register(self, connection: Connection) -> None:
        self.sessions[connection.session_id].add(connection)
        self.subscribe(connection, f"user:{connection.user_id}")

    def unsubscribe(self, connection: Connection, topic: str) -> None:
        connection.topics.discard(topic)
        self.topics[topic].discard(connection)
        if not self.topics[topic]:
            del self.topics[topic]

    def subscribe_user(self, user_id: int, topic: str) -> None:
        for connection in self.topics.get(f"user:{user_id}", ()):
            self.subscribe(connection, topic)

    def unsubscribe_user(self, user_id: int, topic: str) -> None:
        for connection in self.topics.get(f"user:{user_id}", ()):
            self.unsubscribe(connection, topic)

    def unregister(self, connection: Connection) -> None:
        for topic in list(connection.topics):
            self.unsubscribe(connection, topic)
        self.sessions[connection.session_id].discard(connection)
        if not self.sessions[connection.session_id]:
            del self.sessions[connection.session_id]

    def publish(
        self,
        topic: str,
        event: ServerEvent,
        *,
        exclude_user_id: int | None = None,
        droppable: bool = False,
    ) -> None:
        self._deliver(
            server_event_adapter.dump_json(event).decode(),
            self.topics.get(topic, ()),
            exclude_user_id=exclude_user_id,
            droppable=droppable,
        )

    def publish_union(self, topics: Iterable[str], event: ServerEvent) -> None:
        self._deliver(
            server_event_adapter.dump_json(event).decode(),
            set().union(*(self.topics.get(topic, ()) for topic in topics)),
            exclude_user_id=None,
            droppable=False,
        )

    def _deliver(
        self,
        frame: str,
        connections: Iterable[Connection],
        *,
        exclude_user_id: int | None,
        droppable: bool,
    ) -> None:
        for connection in connections:
            if connection.user_id == exclude_user_id:
                continue
            try:
                connection.queue.put_nowait(frame)
            except asyncio.QueueFull:
                if not droppable:
                    self.close(connection, 1013)

    def close(self, connection: Connection, code: int) -> None:
        if connection.closing:
            return
        connection.closing = True
        if connection.writer:
            connection.writer.cancel()
        task = asyncio.create_task(connection.send_close(code))
        self.closers.add(task)
        task.add_done_callback(self.closers.discard)

    def close_session(self, session_id: int, code: int) -> None:
        for connection in list(self.sessions.get(session_id, ())):
            self.close(connection, code)

    def close_user(self, user_id: int, code: int) -> None:
        for connection in list(self.topics.get(f"user:{user_id}", ())):
            self.close(connection, code)

    async def revoke_membership(self, user_id: int, chat_id: int, cause: MembershipCause) -> None:
        topic = f"chat:{chat_id}"
        self.unsubscribe_user(user_id, topic)
        async with self.user_locks[user_id]:
            self.publish(
                f"user:{user_id}",
                MembershipRevoked(membership=MembershipRef(chat_id=chat_id, cause=cause)),
            )
            self.unsubscribe_user(user_id, topic)
        if cause is not MembershipCause.deleted:
            self.publish(topic, MemberLeft(member=MemberRef(chat_id=chat_id, user_id=user_id)))


hub = Hub()


async def run_after_commit(work: AfterCommit) -> None:
    try:
        await work()
    except Exception:
        logger.warning("Post-commit step failed", exc_info=True)
