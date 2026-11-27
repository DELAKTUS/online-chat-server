"""In-process sliding-window rate limiter."""

import math
import time
from collections import deque

MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.stamps: dict[str, deque[float]] = {}

    def retry_after(self, key: str) -> int:
        stamps = self.stamps.get(key)
        if stamps is None:
            return 0
        now = time.monotonic()
        while stamps and now - stamps[0] >= self.window_seconds:
            stamps.popleft()
        if not stamps:
            del self.stamps[key]
            return 0
        if len(stamps) < self.limit:
            return 0
        return max(1, math.ceil(stamps[-self.limit] + self.window_seconds - now))

    def record(self, key: str) -> None:
        now = time.monotonic()
        if len(self.stamps) > MAX_KEYS:
            # Spraying many distinct keys would otherwise grow memory forever.
            self.stamps = {
                k: v for k, v in self.stamps.items() if now - v[-1] < self.window_seconds
            }
        self.stamps.setdefault(key, deque()).append(now)

    def clear(self, key: str) -> None:
        self.stamps.pop(key, None)
