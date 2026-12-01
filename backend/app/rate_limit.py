"""Simple in-memory sliding-window rate limiter (per key).

Redis is optional: if REDIS_URL is set, a future deployment may swap this
for a Redis-backed limiter, but the in-memory fallback is the working
default and requires no extra service. Documented in DEPLOY.md.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True


limiter = InMemoryRateLimiter()
