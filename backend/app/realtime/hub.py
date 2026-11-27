import asyncio
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect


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

    def subscribe(self, connection: Connection, topic: str) -> None:
        self.topics[topic].add(connection)
        connection.topics.add(topic)

    def register(self, connection: Connection) -> None:
        self.sessions[connection.session_id].add(connection)
        self.subscribe(connection, f"user:{connection.user_id}")

    def unregister(self, connection: Connection) -> None:
        for topic in connection.topics:
            self.topics[topic].discard(connection)
            if not self.topics[topic]:
                del self.topics[topic]
        self.sessions[connection.session_id].discard(connection)
        if not self.sessions[connection.session_id]:
            del self.sessions[connection.session_id]

    def close(self, connection: Connection, code: int) -> None:
        if connection.closing:
            return
        connection.closing = True
        if connection.writer:
            connection.writer.cancel()
        task = asyncio.create_task(connection.send_close(code))
        self.closers.add(task)
        task.add_done_callback(self.closers.discard)


hub = Hub()
