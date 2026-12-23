"""Tests for sampling and the aggregation buffer."""

import random
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

import pytest  # noqa: E402

from apiattic_sdk.buffer import UsageBuffer  # noqa: E402
from apiattic_sdk.signals import RESPONSE, Signal  # noqa: E402


def make_signal(path="id", client="mobile-ios", route="/orders"):
    return Signal(
        client_id=client,
        method="GET",
        route=route,
        path=path,
        signal_type=RESPONSE,
        source="payload",
    )


def test_rejects_invalid_sample_rate():
    with pytest.raises(ValueError):
        UsageBuffer(sample_rate=1.5)


def test_full_sampling_records_everything():
    buffer = UsageBuffer(sample_rate=1.0)
    buffer.record_request([make_signal("id"), make_signal("total")])
    assert len(buffer.snapshot()) == 2


def test_counts_accumulate_across_requests():
    buffer = UsageBuffer(sample_rate=1.0)
    for _ in range(5):
        buffer.record_request([make_signal("id")])
    assert buffer.snapshot()[0]["count"] == 5


def test_zero_sampling_still_records_a_new_shape_once():
    buffer = UsageBuffer(sample_rate=0.0)
    buffer.record_request([make_signal("id")])
    buffer.record_request([make_signal("id")])
    buffer.record_request([make_signal("id")])
    rows = buffer.snapshot()
    assert len(rows) == 1
    assert rows[0]["count"] == 1
    assert buffer.skipped == 2


def test_zero_sampling_records_each_distinct_new_path():
    buffer = UsageBuffer(sample_rate=0.0)
    buffer.record_request([make_signal("id"), make_signal("total")])
    assert sorted(row["path"] for row in buffer.snapshot()) == ["id", "total"]


def test_same_path_on_different_routes_is_a_different_shape():
    buffer = UsageBuffer(sample_rate=0.0)
    buffer.record_request([make_signal("id", route="/orders")])
    buffer.record_request([make_signal("id", route="/customers/{customer_id}")])
    assert len(buffer.snapshot()) == 2


def test_different_clients_are_counted_separately():
    buffer = UsageBuffer(sample_rate=1.0)
    buffer.record_request([make_signal("id", client="mobile-ios")])
    buffer.record_request([make_signal("id", client="partner-acme")])
    assert len(buffer.snapshot()) == 2


def test_sampling_is_deterministic_with_a_seeded_rng():
    # snapshot() records first_seen and last_seen from the clock, so without a
    # fixed one this compares timestamps and only passes where the clock is
    # coarse enough that both buffers get the same reading, as on Windows.
    def frozen():
        return 1000.0

    first = UsageBuffer(sample_rate=0.5, rng=random.Random(99), clock=frozen)
    second = UsageBuffer(sample_rate=0.5, rng=random.Random(99), clock=frozen)
    for index in range(40):
        signal = make_signal(f"field_{index % 4}")
        first.record_request([signal])
        second.record_request([signal])
    assert first.snapshot() == second.snapshot()


def test_key_cap_sets_overflow_and_stops_new_keys():
    buffer = UsageBuffer(sample_rate=1.0, max_keys=3)
    for index in range(10):
        buffer.record_request([make_signal(f"field_{index}")])
    assert len(buffer.snapshot()) == 3
    assert buffer.overflowed is True


def test_existing_keys_still_increment_after_overflow():
    buffer = UsageBuffer(sample_rate=1.0, max_keys=2)
    for index in range(5):
        buffer.record_request([make_signal(f"field_{index}")])
    buffer.record_request([make_signal("field_0")])
    counts = {row["path"]: row["count"] for row in buffer.snapshot()}
    assert counts["field_0"] == 2


def test_snapshot_does_not_clear_but_drain_does():
    buffer = UsageBuffer(sample_rate=1.0)
    buffer.record_request([make_signal("id")])
    assert len(buffer.snapshot()) == 1
    assert len(buffer.snapshot()) == 1
    assert len(buffer.drain()) == 1
    assert buffer.snapshot() == []


def test_rows_carry_the_sample_rate_and_timestamps():
    buffer = UsageBuffer(sample_rate=0.25, clock=lambda: 1000.0)
    buffer.record_request([make_signal("id")])
    row = buffer.snapshot()[0]
    assert row["sample_rate"] == 0.25
    assert row["first_seen"] == 1000.0
    assert row["last_seen"] == 1000.0


def test_empty_signal_list_records_nothing():
    buffer = UsageBuffer(sample_rate=1.0)
    assert buffer.record_request([]) == 0
    assert buffer.snapshot() == []


def test_concurrent_writers_lose_no_counts():
    buffer = UsageBuffer(sample_rate=1.0)

    def worker():
        for _ in range(100):
            buffer.record_request([make_signal("id")])

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert buffer.snapshot()[0]["count"] == 1000
