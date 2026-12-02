"""In-memory aggregation of usage signals, with sampling.

Two costs are being controlled: the CPU spent observing requests, and the
network traffic spent reporting them. Sampling handles the first, aggregation
handles the second.

Sampling is decided per request, not per signal, so a sampled response
contributes a consistent picture of itself rather than a random subset of its
own fields.

One exception overrides sampling: a field path never seen before on this route
is always recorded. A brand new, rarely used field is precisely the one a
sampled-only system would wrongly report as dead.
"""

import random
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class UsageKey:
    """What is being counted. Frozen, so it can be a dictionary key."""

    client_id: str
    method: str
    route: str
    path: str
    signal_type: str


@dataclass
class UsageEntry:
    """How often it happened, and when."""

    count: int = 0
    first_seen: float = 0.0
    last_seen: float = 0.0


class UsageBuffer:
    """Counts usage signals in memory until they are drained."""

    def __init__(
        self,
        sample_rate: float = 0.1,
        max_keys: int = 5000,
        rng: random.Random | None = None,
        clock=time.time,
    ) -> None:
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate must be between 0.0 and 1.0")

        self.sample_rate = sample_rate
        self.max_keys = max_keys
        self.recorded = 0
        self.skipped = 0
        self.overflowed = False

        self._rng = rng or random.Random()
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: dict[UsageKey, UsageEntry] = {}
        self._known_shapes: set[tuple[str, str, str]] = set()

    def record_request(self, signals) -> int:
        """Record the signals from one request. Returns how many were counted."""
        sampled = self._rng.random() < self.sample_rate
        now = self._clock()
        counted = 0

        with self._lock:
            for signal in signals:
                shape = (signal.route, signal.path, signal.signal_type)
                is_new_shape = shape not in self._known_shapes

                if not sampled and not is_new_shape:
                    self.skipped += 1
                    continue

                key = UsageKey(
                    client_id=signal.client_id,
                    method=signal.method,
                    route=signal.route,
                    path=signal.path,
                    signal_type=signal.signal_type,
                )

                entry = self._entries.get(key)
                if entry is None:
                    if len(self._entries) >= self.max_keys:
                        self.overflowed = True
                        self.skipped += 1
                        continue
                    entry = UsageEntry(count=0, first_seen=now, last_seen=now)
                    self._entries[key] = entry

                entry.count += 1
                entry.last_seen = now

                if len(self._known_shapes) < self.max_keys:
                    self._known_shapes.add(shape)

                self.recorded += 1
                counted += 1

        return counted

    def snapshot(self) -> list[dict]:
        """Return the current counts without clearing them."""
        with self._lock:
            return [self._as_row(key, entry) for key, entry in self._entries.items()]

    def drain(self) -> list[dict]:
        """Return the current counts and empty the buffer, atomically."""
        with self._lock:
            rows = [self._as_row(key, entry) for key, entry in self._entries.items()]
            self._entries.clear()
            return rows

    def _as_row(self, key: UsageKey, entry: UsageEntry) -> dict:
        """One wire-ready record.

        `sample_rate` travels with the counts: a count of 7 taken at rate 0.1
        means something very different from a count of 7 taken at rate 1.0, and
        the estimation in Task 19 needs to know which it has.
        """
        return {
            "client_id": key.client_id,
            "method": key.method,
            "route": key.route,
            "path": key.path,
            "signal_type": key.signal_type,
            "count": entry.count,
            "first_seen": entry.first_seen,
            "last_seen": entry.last_seen,
            "sample_rate": self.sample_rate,
        }
