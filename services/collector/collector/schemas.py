"""The exact shape the collector accepts. Everything arriving is untrusted."""

from typing import Literal

from pydantic import BaseModel, Field

MAX_ROWS_PER_BATCH = 1000


class UsageRow(BaseModel):
    """One aggregated count from an SDK buffer."""

    client_id: str = Field(min_length=1, max_length=64)
    method: str = Field(min_length=1, max_length=10)
    route: str = Field(min_length=1, max_length=255)
    path: str = Field(min_length=1, max_length=512)
    signal_type: Literal["request", "response"]
    count: int = Field(ge=1, le=10_000_000)
    first_seen: float = Field(ge=0)
    last_seen: float = Field(ge=0)
    sample_rate: float = Field(gt=0.0, le=1.0)


class IngestBatchIn(BaseModel):
    """One batch as sent by the SDK flusher."""

    batch_id: str = Field(min_length=8, max_length=64)
    rows: list[UsageRow] = Field(min_length=1, max_length=MAX_ROWS_PER_BATCH)


class IngestResult(BaseModel):
    status: Literal["accepted", "duplicate"]
    rows_applied: int


class FieldSummary(BaseModel):
    """One observed field with its usage totals."""

    method: str
    route: str
    path: str
    signal_type: str
    total_count: int
    consumers: int
    last_seen: str | None = None


class VerdictOut(BaseModel):
    """One judgement, with the evidence behind it."""

    method: str
    route: str
    path: str
    verdict: str
    confidence: float
    safe_to_remove: bool
    recommendation: str
    evidence: dict


class CheckField(BaseModel):
    """One field a pull request proposes to remove."""

    method: str = Field(min_length=1, max_length=10)
    route: str = Field(min_length=1, max_length=255)
    path: str = Field(min_length=1, max_length=512)


class CheckRequest(BaseModel):
    """What the CI gate asks."""

    removed: list[CheckField] = Field(min_length=1, max_length=500)
    window_days: int = Field(default=14, ge=1, le=365)


class CheckResult(BaseModel):
    """What the CI gate is told. Always HTTP 200; the verdict is in the body."""

    blocked: bool
    checked: int
    blocking: list[VerdictOut]
    allowed: list[VerdictOut]
