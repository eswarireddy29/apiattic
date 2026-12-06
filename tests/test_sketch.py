"""Tests for the Count-Min Sketch."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

import pytest  # noqa: E402

from apiattic_sdk.sketch import CountMinSketch  # noqa: E402


def test_rejects_invalid_dimensions():
    with pytest.raises(ValueError):
        CountMinSketch(width=0)
    with pytest.raises(ValueError):
        CountMinSketch(depth=0)


def test_rejects_negative_counts():
    with pytest.raises(ValueError):
        CountMinSketch().add("id", -1)


def test_single_key_is_exact():
    sketch = CountMinSketch()
    sketch.add("customer.fax", 7)
    assert sketch.estimate("customer.fax") == 7


def test_unseen_key_estimates_low():
    sketch = CountMinSketch(width=4096)
    sketch.add("id", 10)
    assert sketch.estimate("never.seen.at.all") == 0


def test_never_underestimates():
    sketch = CountMinSketch(width=256, depth=4)
    truth = {}
    for index in range(2000):
        key = f"route/{index % 400}.field_{index % 97}"
        sketch.add(key, 3)
        truth[key] = truth.get(key, 0) + 3

    for key, true_count in truth.items():
        assert sketch.estimate(key) >= true_count


def test_total_tracks_everything_added():
    sketch = CountMinSketch()
    sketch.add("a", 5)
    sketch.add("b", 2)
    sketch.add("a", 1)
    assert sketch.total == 8


def test_hashing_is_deterministic_across_instances():
    first, second = CountMinSketch(width=512), CountMinSketch(width=512)
    for index in range(500):
        first.add(f"field_{index}")
        second.add(f"field_{index}")
    assert [first.estimate(f"field_{i}") for i in range(500)] == [
        second.estimate(f"field_{i}") for i in range(500)
    ]


def test_memory_is_independent_of_key_count():
    sketch = CountMinSketch(width=1024, depth=4)
    before = sketch.memory_bytes()
    for index in range(50_000):
        sketch.add(f"field_{index}")
    assert sketch.memory_bytes() == before


def test_from_error_bounds_sizes_the_grid():
    sketch = CountMinSketch.from_error_bounds(epsilon=0.001, delta=0.01)
    assert sketch.width >= 2718
    assert sketch.depth >= 4


def test_from_error_bounds_rejects_impossible_values():
    with pytest.raises(ValueError):
        CountMinSketch.from_error_bounds(epsilon=0, delta=0.01)
    with pytest.raises(ValueError):
        CountMinSketch.from_error_bounds(epsilon=0.01, delta=2)


def test_error_stays_within_the_stated_bound():
    sketch = CountMinSketch.from_error_bounds(epsilon=0.01, delta=0.01)
    truth = {}
    for index in range(5000):
        key = f"path_{index % 800}"
        sketch.add(key, 1)
        truth[key] = truth.get(key, 0) + 1

    allowed = sketch.error_bound()
    overestimates = [sketch.estimate(k) - v for k, v in truth.items()]
    assert max(overestimates) <= allowed
