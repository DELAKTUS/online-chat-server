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
        if key not in self.stamps and len(self.stamps) >= MAX_KEYS:
            del self.stamps[next(iter(self.stamps))]
        self.stamps.setdefault(key, deque()).append(now)

    def refund(self, key: str) -> None:
        stamps = self.stamps.get(key)
        if stamps:
            stamps.pop()
            if not stamps:
                del self.stamps[key]

    def clear(self, key: str) -> None:
        self.stamps.pop(key, None)
