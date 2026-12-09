"""Simple in-process sliding-window rate limiter."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from typing import Deque


class RateLimiter:
    """Track request timestamps per client within a rolling time window.

    This limiter is process-local. Deployments with multiple workers or
    instances should use a shared store such as Redis.
    """

    def __init__(self, limit: int, window_seconds: int) -> None:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        if window_seconds < 1:
            raise ValueError("window_seconds must be at least 1")
        self.limit = limit
        self.window_seconds = window_seconds
        self._requests: dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, client_key: str) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = monotonic()
        with self._lock:
            timestamps = self._requests[client_key]
            cutoff = now - self.window_seconds
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= self.limit:
                retry_after = max(
                    1, int(self.window_seconds - (now - timestamps[0]) + 0.999)
                )
                return False, 0, retry_after

            timestamps.append(now)
            return True, self.limit - len(timestamps), 0
