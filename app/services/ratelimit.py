"""Tiny in-memory sliding-window rate limiter (per process).

Good enough to stop a single client from burning the LLM budget on the free
single-instance deployment. Swap for a shared store if the API is ever scaled
horizontally.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    MAX_KEYS = 10_000  # bound memory: a client cannot grow the table without limit

    def __init__(self, limit: int, window_seconds: float = 3600.0) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            if len(self._hits) >= self.MAX_KEYS:
                self._evict(now)
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def _evict(self, now: float) -> None:
        """Drop buckets whose hits have all expired; if that frees nothing, drop the oldest."""
        for key in [k for k, h in self._hits.items() if not h or now - h[-1] > self.window]:
            del self._hits[key]
        if len(self._hits) >= self.MAX_KEYS:
            for key in sorted(self._hits, key=lambda k: self._hits[k][-1])[: self.MAX_KEYS // 10]:
                del self._hits[key]


class DailyCap:
    """Global per-UTC-day request counter (budget guard across all clients)."""

    def __init__(self, cap: int) -> None:
        self.cap = cap
        self._day = ""
        self._count = 0
        self._lock = threading.Lock()

    def allow(self) -> bool:
        if self.cap <= 0:
            return True
        today = time.strftime("%Y-%m-%d", time.gmtime())
        with self._lock:
            if today != self._day:
                self._day, self._count = today, 0
            if self._count >= self.cap:
                return False
            self._count += 1
            return True

    def used(self) -> int:
        today = time.strftime("%Y-%m-%d", time.gmtime())
        with self._lock:
            return self._count if today == self._day else 0
