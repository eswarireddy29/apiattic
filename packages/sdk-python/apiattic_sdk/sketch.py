"""Count-Min Sketch: approximate counting in fixed memory.

A grid of counters, `depth` rows by `width` columns. Each key hashes to one
column per row. Adding increments every one of its columns; estimating takes
the minimum across them.

Collisions can only push a counter up, never down, so:

    estimate(key) >= true_count(key)        always
    estimate(key) <= true_count(key) + eps * total    with probability 1 - delta

Memory is fixed regardless of how many distinct keys are counted, and no key
is ever stored. That is the whole trade: unbounded cardinality for bounded
memory and a one-sided error.

Hashing uses blake2b rather than Python's built-in hash(), because hash() for
strings is randomised per process — the same key would land in different
columns on every run, making results unreproducible.
"""

import hashlib
import math
from array import array

DEFAULT_WIDTH = 2048
DEFAULT_DEPTH = 5
COUNTER_TYPE = "L"  # unsigned long


class CountMinSketch:
    """Approximate frequency counter in fixed memory."""

    def __init__(self, width: int = DEFAULT_WIDTH, depth: int = DEFAULT_DEPTH) -> None:
        if width < 1 or depth < 1:
            raise ValueError("width and depth must both be at least 1")
        self.width = width
        self.depth = depth
        self.total = 0
        self._rows = [array(COUNTER_TYPE, [0]) * width for _ in range(depth)]

    @classmethod
    def from_error_bounds(cls, epsilon: float, delta: float) -> "CountMinSketch":
        """Size the sketch from the error guarantee you want.

        epsilon: allowed overestimate as a fraction of the total count.
        delta:   probability of exceeding that overestimate.

        >>> sketch = CountMinSketch.from_error_bounds(epsilon=0.001, delta=0.01)
        >>> sketch.width >= 2718
        True
        """
        if not 0 < epsilon < 1 or not 0 < delta < 1:
            raise ValueError("epsilon and delta must each be between 0 and 1")
        width = math.ceil(math.e / epsilon)
        depth = max(1, math.ceil(math.log(1 / delta)))
        return cls(width=width, depth=depth)

    def _positions(self, key: str):
        """Yield (row, column) for this key — one column per row."""
        encoded = key.encode("utf-8")
        for row in range(self.depth):
            digest = hashlib.blake2b(
                encoded, digest_size=8, salt=str(row).encode("utf-8")
            ).digest()
            yield row, int.from_bytes(digest, "big") % self.width

    def add(self, key: str, count: int = 1) -> None:
        """Record `count` occurrences of `key`."""
        if count < 0:
            raise ValueError("count cannot be negative; the sketch cannot subtract")
        for row, column in self._positions(key):
            self._rows[row][column] += count
        self.total += count

    def estimate(self, key: str) -> int:
        """Return the estimated count: the minimum across the key's columns."""
        return min(self._rows[row][column] for row, column in self._positions(key))

    def memory_bytes(self) -> int:
        """Bytes held by the counter grid. Independent of how many keys were added."""
        return self.width * self.depth * self._rows[0].itemsize

    def error_bound(self) -> float:
        """The additive overestimate this sketch guarantees at its current total."""
        return (math.e / self.width) * self.total

    def __repr__(self) -> str:
        return (
            f"CountMinSketch(width={self.width}, depth={self.depth}, "
            f"total={self.total}, bytes={self.memory_bytes()})"
        )
