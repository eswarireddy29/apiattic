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
