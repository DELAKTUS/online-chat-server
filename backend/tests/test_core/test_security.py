import asyncio
import threading
import time

import pytest
from fastapi import HTTPException

from app.core import security


async def test_concurrent_hashes_are_bounded(monkeypatch):
    monkeypatch.setattr(security, "hash_slots", asyncio.Semaphore(2))
    running = peak = 0

    def slow_hash(password: str) -> str:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        time.sleep(0.05)
        running -= 1
        return password

    monkeypatch.setattr(security.password_hash, "hash", slow_hash)

    await asyncio.gather(*(security.hash_password("p") for _ in range(6)))

    assert peak == 2


async def test_requests_beyond_the_queue_limit_are_refused_and_slots_recover(monkeypatch):
    monkeypatch.setattr(security.settings, "PASSWORD_HASH_QUEUE_LIMIT", 2)
    monkeypatch.setattr(security, "hash_slots", asyncio.Semaphore(1))
    release = threading.Event()

    def blocked_hash(password: str) -> str:
        release.wait(timeout=5)
        return password

    monkeypatch.setattr(security.password_hash, "hash", blocked_hash)
    waiting = [asyncio.create_task(security.hash_password("p")) for _ in range(2)]
    await asyncio.sleep(0.05)

    with pytest.raises(HTTPException) as refused:
        await security.hash_password("p")
    release.set()
    await asyncio.gather(*waiting)

    assert refused.value.status_code == 503
    assert await security.hash_password("p") == "p"
