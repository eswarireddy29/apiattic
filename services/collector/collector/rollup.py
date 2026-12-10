"""Compact old hourly usage rows into daily rows, and purge what is too old.

Without this, usage_bucket grows without limit: a realistic API with 5,000
field identities and 20 consumers produces about 2.4 million hourly rows a day.

What a rollup must preserve, because every verdict depends on it:
  - SUM(count)      how often the field was used
  - MAX(last_seen)  when it was last used

Sample rate needs care. A plain average across hours would weight an hour with
three observations the same as an hour with ten thousand. The rollup therefore
stores a count-weighted average: SUM(count * sample_rate) / SUM(count).

Insert and delete happen in one transaction, so the job is idempotent: either
the day rows exist and the hour rows are gone, or nothing changed.
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

logger = logging.getLogger("apiattic.rollup")

DEFAULT_ROLLUP_AFTER_DAYS = 7
DEFAULT_RETAIN_DAYS = 90

_ROLLUP_SQL = text(
    """
    INSERT INTO usage_bucket
        (field_id, consumer_id, bucket_start, bucket_size, count, sample_rate, last_seen)
    SELECT
        field_id,
        consumer_id,
        date_trunc('day', bucket_start) AS day_start,
        'day',
        SUM(count),
        SUM(count * sample_rate) / NULLIF(SUM(count), 0),
        MAX(last_seen)
    FROM usage_bucket
    WHERE bucket_size = 'hour' AND bucket_start < :cutoff
    GROUP BY field_id, consumer_id, date_trunc('day', bucket_start)
    ON CONFLICT (field_id, consumer_id, bucket_start, bucket_size)
    DO UPDATE SET
        count = usage_bucket.count + EXCLUDED.count,
        sample_rate = EXCLUDED.sample_rate,
        last_seen = GREATEST(usage_bucket.last_seen, EXCLUDED.last_seen)
    """
)

_DELETE_ROLLED_SQL = text(
    "DELETE FROM usage_bucket WHERE bucket_size = 'hour' AND bucket_start < :cutoff"
)

_PURGE_SQL = text("DELETE FROM usage_bucket WHERE bucket_start < :cutoff")

_COUNT_ROLLABLE_SQL = text(
    "SELECT COUNT(*) FROM usage_bucket"
    " WHERE bucket_size = 'hour' AND bucket_start < :cutoff"
)


def _cutoff(days: int, now: datetime | None = None) -> datetime:
    reference = now or datetime.now(timezone.utc)
    return reference - timedelta(days=days)


def rollup_hours_to_days(
    session,
    rollup_after_days: int = DEFAULT_ROLLUP_AFTER_DAYS,
    now: datetime | None = None,
) -> dict:
    """Compact hourly rows older than the cutoff into daily rows.

    Caller commits. Returns how many hourly rows were compacted.
    """
    cutoff = _cutoff(rollup_after_days, now)
    rollable = session.execute(_COUNT_ROLLABLE_SQL, {"cutoff": cutoff}).scalar()

    if not rollable:
        return {"cutoff": cutoff.isoformat(), "hours_compacted": 0}

    session.execute(_ROLLUP_SQL, {"cutoff": cutoff})
    session.execute(_DELETE_ROLLED_SQL, {"cutoff": cutoff})

    logger.info("rolled up %s hourly rows older than %s", rollable, cutoff.date())
    return {"cutoff": cutoff.isoformat(), "hours_compacted": rollable}


def purge_old_buckets(
    session,
    retain_days: int = DEFAULT_RETAIN_DAYS,
    now: datetime | None = None,
) -> dict:
    """Delete every bucket older than the retention window. Caller commits."""
    cutoff = _cutoff(retain_days, now)
    deleted = session.execute(_PURGE_SQL, {"cutoff": cutoff}).rowcount
    if deleted:
        logger.info("purged %s buckets older than %s", deleted, cutoff.date())
    return {"cutoff": cutoff.isoformat(), "rows_purged": deleted}
