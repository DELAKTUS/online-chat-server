"""In-process sliding-window rate limiter."""

import time

MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.stamps: dict[str, list[float]] = {}

    def retry_after(self, key: str) -> int:
        return 0

    def record(self, key: str) -> None:
        self.stamps.setdefault(key, []).append(time.monotonic())

    def clear(self, key: str) -> None:
        return None
