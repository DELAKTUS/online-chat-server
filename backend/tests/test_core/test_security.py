import asyncio
import time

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
