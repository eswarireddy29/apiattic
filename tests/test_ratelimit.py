"""Rate limiter behaviour, with an injected clock so nothing sleeps."""

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.ratelimit import RateLimiter  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_requests_within_the_limit_are_allowed():
    limiter = RateLimiter(limit=3, window_seconds=60.0, clock=FakeClock())
    assert [limiter.allow("p1") for _ in range(3)] == [True, True, True]


def test_the_request_after_the_limit_is_refused():
    limiter = RateLimiter(limit=2, window_seconds=60.0, clock=FakeClock())
    limiter.allow("p1")
    limiter.allow("p1")
    assert limiter.allow("p1") is False


def test_a_new_window_allows_requests_again():
    clock = FakeClock()
    limiter = RateLimiter(limit=1, window_seconds=60.0, clock=clock)
    assert limiter.allow("p1") is True
    assert limiter.allow("p1") is False
    clock.advance(60.0)
    assert limiter.allow("p1") is True


def test_projects_are_counted_separately():
    limiter = RateLimiter(limit=1, window_seconds=60.0, clock=FakeClock())
    assert limiter.allow("p1") is True
    assert limiter.allow("p2") is True
    assert limiter.allow("p1") is False


def test_retry_after_is_within_the_window():
    clock = FakeClock()
    limiter = RateLimiter(limit=1, window_seconds=60.0, clock=clock)
    limiter.allow("p1")
    clock.advance(10.0)
    retry = limiter.retry_after("p1")
    assert 1 <= retry <= 60


def test_a_non_positive_limit_is_rejected():
    with pytest.raises(ValueError):
        RateLimiter(limit=0, window_seconds=60.0)


def test_a_non_positive_window_is_rejected():
    with pytest.raises(ValueError):
        RateLimiter(limit=1, window_seconds=0.0)


def test_expired_windows_are_pruned():
    from collector.ratelimit import PRUNE_THRESHOLD

    clock = FakeClock()
    limiter = RateLimiter(limit=5, window_seconds=60.0, clock=clock)
    for index in range(PRUNE_THRESHOLD + 1):
        limiter.allow(f"project-{index}")
    clock.advance(61.0)
    limiter.allow("trigger-the-prune")

    assert len(limiter._windows) < PRUNE_THRESHOLD


def test_the_ingest_dependency_returns_429_when_over_the_limit(monkeypatch):
    """Proves the wiring, not just the limiter."""
    from collector import main

    monkeypatch.setattr(
        main,
        "INGEST_LIMITER",
        RateLimiter(limit=1, window_seconds=60.0, clock=FakeClock()),
    )

    assert main.enforce_ingest_rate_limit(project_id=7) == 7

    with pytest.raises(HTTPException) as error:
        main.enforce_ingest_rate_limit(project_id=7)

    assert error.value.status_code == 429
    assert "Retry-After" in error.value.headers
