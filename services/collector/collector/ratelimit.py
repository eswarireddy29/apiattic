"""A per-project fixed-window rate limiter.

Limitation, stated plainly: the counters live in this process's memory. With
more than one worker or instance, each keeps its own counters, so the effective
limit is the configured limit multiplied by the number of processes. The usual
remedy is a shared store such as Redis, which this project does not have
because it must cost nothing to run. For a single-instance deployment the limit
is exact, and that is what this project targets.
"""

import threading
import time

PRUNE_THRESHOLD = 1000


class RateLimiter:
    """Allows `limit` events per `window_seconds` for each key."""

    def __init__(self, limit: int, window_seconds: float, clock=time.monotonic) -> None:
        if limit <= 0:
            raise ValueError("limit must be positive")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")

        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._windows: dict[object, tuple[float, int]] = {}

    def allow(self, key) -> bool:
        """Record an event and say whether it is within the limit."""
        now = self._clock()
        with self._lock:
            if len(self._windows) > PRUNE_THRESHOLD:
                self._prune(now)

            start, count = self._windows.get(key, (now, 0))
            if now - start >= self.window_seconds:
                start, count = now, 0

            if count >= self.limit:
                self._windows[key] = (start, count)
                return False

            self._windows[key] = (start, count + 1)
            return True

    def retry_after(self, key) -> int:
        """Whole seconds until this key's window resets, at least 1."""
        now = self._clock()
        with self._lock:
            start, _ = self._windows.get(key, (now, 0))
        return max(1, int(self.window_seconds - (now - start)) + 1)

    def reset(self) -> None:
        with self._lock:
            self._windows.clear()

    def _prune(self, now: float) -> None:
        """Drop expired windows so the dictionary cannot grow without bound."""
        expired = [
            key
            for key, (start, _) in self._windows.items()
            if now - start >= self.window_seconds
        ]
        for key in expired:
            del self._windows[key]
