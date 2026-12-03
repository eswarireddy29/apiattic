"""Tests for batching, retries and fail-open delivery."""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "sdk-python"))

from apiattic_sdk.buffer import UsageBuffer  # noqa: E402
from apiattic_sdk.flusher import Flusher  # noqa: E402
from apiattic_sdk.signals import RESPONSE, Signal  # noqa: E402


class FakeTransport:
    """A transport that records what it received and can fail on demand."""

    def __init__(self, fail_times: int = 0):
        self.batches: list[dict] = []
        self.fail_times = fail_times
        self.calls = 0

    def __call__(self, batch: dict) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("collector unreachable")
        self.batches.append(batch)


def make_signal(path: str) -> Signal:
    return Signal(
        client_id="mobile-ios",
        method="GET",
        route="/orders",
        path=path,
        signal_type=RESPONSE,
        source="payload",
    )


def filled_buffer(field_count: int = 3) -> UsageBuffer:
    buffer = UsageBuffer(sample_rate=1.0)
    buffer.record_request([make_signal(f"field_{n}") for n in range(field_count)])
    return buffer


def test_empty_buffer_sends_nothing():
    transport = FakeTransport()
    result = Flusher(UsageBuffer(), transport).flush_once()
    assert transport.calls == 0
    assert result.rows_sent == 0
    assert result.ok is True


def test_rows_are_delivered_and_buffer_emptied():
    buffer = filled_buffer(3)
    transport = FakeTransport()
    result = Flusher(buffer, transport).flush_once()
    assert result.rows_sent == 3
    assert len(transport.batches[0]["rows"]) == 3
    assert buffer.snapshot() == []


def test_rows_are_split_into_batches():
    buffer = filled_buffer(10)
    transport = FakeTransport()
    result = Flusher(buffer, transport, max_batch_rows=4).flush_once()
    assert result.batches == 3
    assert [len(b["rows"]) for b in transport.batches] == [4, 4, 2]


def test_each_batch_has_a_unique_id():
    buffer = filled_buffer(10)
    transport = FakeTransport()
    Flusher(buffer, transport, max_batch_rows=4).flush_once()
    ids = [batch["batch_id"] for batch in transport.batches]
    assert len(set(ids)) == len(ids)


def test_retry_reuses_the_same_batch_id():
    buffer = filled_buffer(2)
    sent_ids = []

    class RecordingTransport(FakeTransport):
        def __call__(self, batch):
            sent_ids.append(batch["batch_id"])
            super().__call__(batch)

    transport = RecordingTransport(fail_times=1)
    Flusher(buffer, transport).flush_once()
    assert len(sent_ids) == 2
    assert sent_ids[0] == sent_ids[1]


def test_succeeds_after_one_failure():
    buffer = filled_buffer(2)
    transport = FakeTransport(fail_times=1)
    result = Flusher(buffer, transport).flush_once()
    assert result.rows_sent == 2
    assert result.rows_dropped == 0
    assert result.attempts == 2


def test_permanent_failure_drops_the_batch():
    buffer = filled_buffer(2)
    transport = FakeTransport(fail_times=99)
    result = Flusher(buffer, transport, max_attempts=2).flush_once()
    assert result.rows_sent == 0
    assert result.rows_dropped == 2
    assert result.ok is False


def test_flush_never_raises_even_when_transport_always_fails():
    buffer = filled_buffer(5)

    def exploding_transport(batch):
        raise RuntimeError("boom")

    result = Flusher(buffer, exploding_transport).flush_once()
    assert result.rows_dropped == 5


def test_totals_accumulate_across_flushes():
    transport = FakeTransport()
    flusher = Flusher(filled_buffer(3), transport)
    flusher.flush_once()
    flusher._buffer = filled_buffer(2)
    flusher.flush_once()
    assert flusher.total_rows_sent == 5


def test_dropped_rows_are_counted_in_totals():
    flusher = Flusher(filled_buffer(4), FakeTransport(fail_times=99))
    flusher.flush_once()
    assert flusher.total_rows_dropped == 4
    assert flusher.total_rows_sent == 0


def test_background_thread_flushes_on_its_interval():
    buffer = filled_buffer(2)
    transport = FakeTransport()
    flusher = Flusher(buffer, transport, interval=0.05)
    flusher.start()
    time.sleep(0.3)
    flusher.stop()
    assert transport.calls >= 1
    assert buffer.snapshot() == []


def test_stop_performs_a_final_flush():
    buffer = filled_buffer(2)
    transport = FakeTransport()
    flusher = Flusher(buffer, transport, interval=60.0)
    flusher.start()
    result = flusher.stop()
    assert result.rows_sent == 2


def test_transport_receives_rows_exactly_as_drained():
    buffer = filled_buffer(1)
    expected = buffer.snapshot()
    transport = FakeTransport()
    Flusher(buffer, transport).flush_once()
    assert transport.batches[0]["rows"] == expected
