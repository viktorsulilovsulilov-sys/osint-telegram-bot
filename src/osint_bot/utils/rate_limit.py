"""Simple per-user in-memory rate limiter."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict


class RateLimiter:
    """Leaky-bucket-ish limiter: N requests per `window` seconds per user."""

    def __init__(self, max_requests: int = 5, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window = window_seconds
        self._hits: dict[int, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def check(self, user_id: int) -> tuple[bool, float]:
        """Return (allowed, retry_after_seconds)."""
        async with self._lock:
            now = time.monotonic()
            hits = [t for t in self._hits[user_id] if now - t < self.window]
            if len(hits) >= self.max_requests:
                retry = self.window - (now - hits[0])
                self._hits[user_id] = hits
                return False, max(0.0, retry)
            hits.append(now)
            self._hits[user_id] = hits
            return True, 0.0
