import asyncio
import logging

import pytest

from app.core.config import settings
from app.core.lifespan import lifespan
from app.main import app
from app.realtime.presence import presence
from app.services.attachment import attachment_service


@pytest.fixture(autouse=True)
def attachment_sweeps(monkeypatch):
    calls = []

    async def stub(db):
        calls.append(db)

    monkeypatch.setattr(attachment_service, "sweep", stub)
    return calls


def sweep_task() -> asyncio.Task | None:
    return next((t for t in asyncio.all_tasks() if t.get_name() == "presence-sweep"), None)


async def test_lifespan_runs_the_presence_sweep_and_stops_it_on_shutdown(monkeypatch):
    sweeps = []
    monkeypatch.setattr(settings, "PRESENCE_SWEEP_SECONDS", 0.01)
    monkeypatch.setattr(presence, "sweep", lambda: sweeps.append(1))

    async with lifespan(app):
        task = sweep_task()
        assert task is not None
        await asyncio.sleep(0.1)
        assert sweeps

    assert task.done()


async def test_a_failed_sweep_is_logged_and_later_sweeps_run(monkeypatch, caplog):
    recovered = asyncio.Event()
    attempts = 0

    def fail_once() -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("boom")
        recovered.set()

    monkeypatch.setattr(settings, "PRESENCE_SWEEP_SECONDS", 0.01)
    monkeypatch.setattr(presence, "sweep", fail_once)

    with caplog.at_level(logging.ERROR):
        async with lifespan(app):
            await asyncio.wait_for(recovered.wait(), timeout=1)

    assert "Presence sweep failed" in caplog.text


async def test_the_attachment_sweep_is_awaited_once_before_the_lifespan_yields(attachment_sweeps):
    async with lifespan(app):
        assert len(attachment_sweeps) == 1
