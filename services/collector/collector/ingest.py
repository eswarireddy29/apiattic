"""Write a batch of usage rows into the database, exactly once.

Three guarantees:

1. A replayed batch id is recognised and ignored, so retries never double-count.
2. Every write is an upsert, so concurrent batches cannot create duplicate rows.
3. Everything happens in one transaction: the batch is fully applied, or not at
   all, and the "already processed" record is never written without the counts.
"""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from collector.models import Consumer, Field, IngestBatch, UsageBucket


def floor_to_hour(epoch_seconds: float) -> datetime:
    """Round a timestamp down to the start of its UTC hour."""
    moment = datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
    return moment.replace(minute=0, second=0, microsecond=0)


def _claim_batch(session, project_id: int, batch) -> bool:
    """Record this batch id. Returns False if it was already processed."""
    statement = (
        pg_insert(IngestBatch)
        .values(
            project_id=project_id,
            batch_id=batch.batch_id,
            row_count=len(batch.rows),
        )
        .on_conflict_do_nothing(index_elements=["project_id", "batch_id"])
        .returning(IngestBatch.id)
    )
    return session.execute(statement).scalar() is not None


def _upsert_consumers(session, project_id: int, names: set[str]) -> dict[str, int]:
    """Ensure every consumer exists; return name -> id."""
    if not names:
        return {}

    session.execute(
        pg_insert(Consumer)
        .values([{"project_id": project_id, "name": name} for name in sorted(names)])
        .on_conflict_do_nothing(index_elements=["project_id", "name"])
    )

    rows = session.execute(
        select(Consumer.name, Consumer.id).where(
            Consumer.project_id == project_id, Consumer.name.in_(names)
        )
    ).all()
    return {name: consumer_id for name, consumer_id in rows}


def _upsert_fields(session, project_id: int, rows) -> dict[tuple, int]:
    """Ensure every observed field exists; return identity tuple -> id."""
    identities = {
        (row.method.upper(), row.route, row.path, row.signal_type) for row in rows
    }
    if not identities:
        return {}

    session.execute(
        pg_insert(Field)
        .values(
            [
                {
                    "project_id": project_id,
                    "method": method,
                    "route": route,
                    "path": path,
                    "signal_type": signal_type,
                }
                for method, route, path, signal_type in sorted(identities)
            ]
        )
        .on_conflict_do_nothing(
            index_elements=["project_id", "method", "route", "path", "signal_type"]
        )
    )

    found = session.execute(
        select(
            Field.method, Field.route, Field.path, Field.signal_type, Field.id
        ).where(Field.project_id == project_id)
    ).all()

    return {
        (method, route, path, signal_type): field_id
        for method, route, path, signal_type, field_id in found
        if (method, route, path, signal_type) in identities
    }


def record_batch(session, project_id: int, batch) -> dict:
    """Apply one batch. Caller commits."""
    if not _claim_batch(session, project_id, batch):
        return {"status": "duplicate", "rows_applied": 0}

    consumer_ids = _upsert_consumers(
        session, project_id, {row.client_id for row in batch.rows}
    )
    field_ids = _upsert_fields(session, project_id, batch.rows)

    bucket_table = UsageBucket.__table__

    for row in batch.rows:
        identity = (row.method.upper(), row.route, row.path, row.signal_type)
        statement = pg_insert(UsageBucket).values(
            field_id=field_ids[identity],
            consumer_id=consumer_ids[row.client_id],
            bucket_start=floor_to_hour(row.last_seen),
            bucket_size="hour",
            count=row.count,
            sample_rate=row.sample_rate,
            last_seen=datetime.fromtimestamp(row.last_seen, tz=timezone.utc),
        )
        statement = statement.on_conflict_do_update(
            index_elements=["field_id", "consumer_id", "bucket_start", "bucket_size"],
            set_={
                "count": bucket_table.c.count + statement.excluded.count,
                "last_seen": func.greatest(
                    bucket_table.c.last_seen, statement.excluded.last_seen
                ),
                "sample_rate": statement.excluded.sample_rate,
            },
        )
        session.execute(statement)

    return {"status": "accepted", "rows_applied": len(batch.rows)}
