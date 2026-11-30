import asyncio
import logging

import pytest

from app.core.config import settings
from app.core.lifespan import lifespan
from app.main import app
from app.realtime.presence import presence
from app.services.attachment import attachment_service
from app.services.auth import auth_service
from app.services.xmpp_client import XmppUnavailable
from app.services.xmpp_gateway import xmpp_bridge
from app.services.xmpp_inbound import deliver_jabber_message
from app.services.xmpp_sync import xmpp_sync


@pytest.fixture(autouse=True)
def attachment_sweeps(monkeypatch):
    calls = []

    async def stub(db):
        calls.append(db)

    monkeypatch.setattr(attachment_service, "sweep", stub)
    return calls


@pytest.fixture(autouse=True)
def site_admin_seeds(monkeypatch):
    calls = []

    async def stub(db):
        calls.append(db)

    monkeypatch.setattr(auth_service, "ensure_site_admin", stub)
    return calls


@pytest.fixture(autouse=True)
def reconciles(monkeypatch):
    calls = []

    async def stub(db):
        calls.append(db)

    monkeypatch.setattr(xmpp_sync, "reconcile", stub)
    return calls


@pytest.fixture(autouse=True)
def bridge_calls(monkeypatch):
    calls = []

    def start(*, on_message):
        calls.append(("start", on_message))

    async def stop():
        calls.append(("stop", None))

    monkeypatch.setattr(xmpp_bridge, "start", start)
    monkeypatch.setattr(xmpp_bridge, "stop", stop)
    return calls


def sweep_task() -> asyncio.Task | None:
    return next((t for t in asyncio.all_tasks() if t.get_name() == "presence-sweep"), None)


def reconcile_task() -> asyncio.Task | None:
    return next((t for t in asyncio.all_tasks() if t.get_name() == "xmpp-reconcile"), None)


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


async def test_the_site_admin_seed_is_awaited_once_before_the_lifespan_yields(site_admin_seeds):
    async with lifespan(app):
        assert len(site_admin_seeds) == 1


async def test_lifespan_runs_the_reconcile_at_once_and_stops_it_on_shutdown(reconciles):
    async with lifespan(app):
        task = reconcile_task()
        assert task is not None
        await asyncio.sleep(0.1)
        assert len(reconciles) == 1

    assert task.done()


async def test_a_blocked_reconcile_does_not_delay_the_lifespan(monkeypatch):
    started = asyncio.Event()

    async def blocked(db):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(xmpp_sync, "reconcile", blocked)

    async with asyncio.timeout(2), lifespan(app):
        await started.wait()
        task = reconcile_task()
        assert task is not None
        assert not task.done()

    assert task.done()


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (XmppUnavailable("down"), "Jabber reconcile could not reach ejabberd"),
        (RuntimeError("boom"), "Jabber reconcile failed"),
    ],
)
async def test_a_failed_reconcile_is_logged_and_retried(monkeypatch, caplog, error, message):
    recovered = asyncio.Event()
    attempts = 0

    async def fail_once(db):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise error
        recovered.set()

    monkeypatch.setattr(settings, "XMPP_RECONCILE_RETRY_SECONDS", 0.01)
    monkeypatch.setattr(xmpp_sync, "reconcile", fail_once)

    with caplog.at_level(logging.WARNING):
        async with lifespan(app):
            await asyncio.wait_for(recovered.wait(), timeout=1)

    assert message in caplog.text


async def test_lifespan_starts_the_bridge_once_and_stops_it_on_shutdown(bridge_calls):
    async with lifespan(app):
        assert bridge_calls == [("start", deliver_jabber_message)]

    assert bridge_calls == [("start", deliver_jabber_message), ("stop", None)]


async def test_lifespan_leaves_the_bridge_off_when_the_xmpp_api_is_disabled(
    bridge_calls, monkeypatch
):
    monkeypatch.setattr(settings, "XMPP_API_ENABLED", False)

    async with lifespan(app):
        assert bridge_calls == []
