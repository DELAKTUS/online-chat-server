import asyncio
import json
from typing import cast

import pytest
from fastapi import WebSocket

from app.core.config import settings
from app.realtime.hub import Connection, Hub
from app.realtime.presence import PresenceTracker
from app.schemas.presence import PresenceStatus


class FakeSocket:
    async def send_text(self, text: str) -> None:
        await asyncio.Event().wait()


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


class World:
    def __init__(self) -> None:
        self.clock = Clock()
        self.hub = Hub()
        self.tracker = PresenceTracker(self.hub, now=self.clock)
        self.observer = self.connect(2, "chat:7", track=False)

    def connect(self, user_id: int, *topics: str, track: bool = True) -> Connection:
        connection = Connection(cast(WebSocket, FakeSocket()), user_id=user_id, session_id=user_id)
        self.hub.register(connection)
        for topic in topics:
            self.hub.subscribe(connection, topic)
        if track:
            self.tracker.opened(connection)
        return connection

    def seen(self) -> list[str]:
        connection = self.observer
        frames = [
            json.loads(connection.queue.get_nowait()) for _ in range(connection.queue.qsize())
        ]
        return [frame["presence"]["status"] for frame in frames]

    def at(self, t: float) -> None:
        self.clock.t = t
        self.tracker.sweep()


@pytest.fixture
def world() -> World:
    return World()


async def test_afk_is_published_at_the_first_sweep_after_sixty_seconds(world):
    tab = world.connect(1, "chat:7")

    world.tracker.activity(tab, 0)
    assert world.seen() == ["online"]
    world.at(30)
    world.at(60)
    assert world.seen() == []

    world.at(61)

    assert world.seen() == ["afk"]
    world.at(62)
    assert world.seen() == []


async def test_a_failed_afk_publish_is_retried_on_the_next_sweep(world, monkeypatch):
    tab = world.connect(1, "chat:7")
    world.tracker.activity(tab, 0)
    assert world.seen() == ["online"]

    def fail_publish(*args):
        raise RuntimeError("publish failed")

    with monkeypatch.context() as patch:
        patch.setattr(world.hub, "publish_union", fail_publish)
        with pytest.raises(RuntimeError, match="publish failed"):
            world.at(61)

    world.at(62)
    assert world.seen() == ["afk"]


async def test_a_user_stays_online_while_either_tab_was_active_and_returns_online_on_activity(
    world,
):
    tab_a = world.connect(1, "chat:7")
    tab_b = world.connect(1, "chat:7")
    world.tracker.activity(tab_a, 0)
    world.clock.t = 30
    world.tracker.activity(tab_b, 0)
    assert world.seen() == ["online"]

    world.at(61)
    world.at(90)
    assert world.seen() == []
    world.at(91)
    assert world.seen() == ["afk"]

    world.tracker.activity(tab_a, 0)

    assert world.seen() == ["online"]


@pytest.mark.parametrize(
    ("idle_ms", "first", "sweep_at", "later"),
    [
        (-5000, ["online"], 61, ["afk"]),
        (3_600_000, ["afk"], 1, []),
        (60_000, ["online"], 1, ["afk"]),
    ],
)
async def test_idle_ms_is_clamped_to_zero_through_61000(world, idle_ms, first, sweep_at, later):
    tab = world.connect(1, "chat:7")

    world.tracker.activity(tab, idle_ms)
    assert world.seen() == first
    world.at(sweep_at)

    assert world.seen() == later


async def test_a_later_frame_never_moves_last_activity_backward(world):
    tab = world.connect(1, "chat:7")
    world.clock.t = 10
    world.tracker.activity(tab, 0)
    world.clock.t = 20
    world.tracker.activity(tab, 30_000)
    assert world.seen() == ["online"]

    world.at(70)
    assert world.seen() == []
    world.at(71)

    assert world.seen() == ["afk"]


async def test_a_tab_that_never_reports_counts_as_idle_after_five_seconds(world):
    world.connect(1, "chat:7")

    world.at(settings.PRESENCE_FIRST_ACTIVITY_SECONDS - 0.1)
    assert world.seen() == []
    world.at(settings.PRESENCE_FIRST_ACTIVITY_SECONDS)

    assert world.seen() == ["afk"]


async def test_an_unreported_tab_neither_replaces_nor_flaps_the_published_status(world):
    tab_a = world.connect(1, "chat:7")
    world.tracker.activity(tab_a, 0)
    assert world.seen() == ["online"]
    tab_c = world.connect(1, "chat:7")

    world.hub.unregister(tab_a)
    world.tracker.closed(tab_a)
    assert world.seen() == []
    world.tracker.activity(tab_c, 0)

    assert world.seen() == []
    assert world.tracker.published[1] is PresenceStatus.online


async def test_the_last_tab_closing_publishes_offline_only_after_the_grace(world, monkeypatch):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.05)
    tab = world.connect(1, "chat:7")
    world.tracker.activity(tab, 0)
    assert world.seen() == ["online"]

    world.tracker.closed(tab)
    world.hub.unregister(tab)
    await asyncio.sleep(0.01)
    assert world.seen() == []
    await asyncio.sleep(0.1)

    assert world.seen() == ["offline"]
    assert 1 not in world.tracker.published


async def test_a_tab_opening_inside_the_grace_cancels_offline(world, monkeypatch):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.05)
    tab = world.connect(1, "chat:7")
    world.tracker.activity(tab, 0)
    assert world.seen() == ["online"]

    world.tracker.closed(tab)
    world.hub.unregister(tab)
    world.connect(1, "chat:7")
    await asyncio.sleep(0.1)

    assert world.seen() == []
    assert world.tracker.published[1] is PresenceStatus.online


async def test_a_user_in_two_chats_with_the_observer_sends_one_frame_per_change(world):
    world.hub.subscribe(world.observer, "chat:8")
    tab = world.connect(1, "chat:7", "chat:8")

    world.tracker.activity(tab, 0)
    assert world.seen() == ["online"]
    world.at(61)

    assert world.seen() == ["afk"]
