"""Rollup and retention tests. Skip when no database is reachable."""

import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

import sqlalchemy  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from collector.database import DATABASE_URL, make_engine  # noqa: E402
from collector.rollup import purge_old_buckets, rollup_hours_to_days  # noqa: E402

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def engine_or_skip():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL is not set")
    try:
        engine = make_engine()
        with engine.connect() as connection:
            connection.execute(sqlalchemy.text("SELECT 1"))
        return engine
    except Exception as exc:
        pytest.skip(f"database not reachable: {exc}")


@pytest.fixture
def scenario():
    """A project with one field, one consumer, and no usage rows yet."""
    engine = engine_or_skip()
    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"rollup-{uuid.uuid4().hex[:8]}"},
        ).scalar()
        consumer_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO consumer (project_id, name) VALUES (:p, 'c1') RETURNING id"
            ),
            {"p": project_id},
        ).scalar()
        field_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO field (project_id, method, route, path, signal_type)"
                " VALUES (:p, 'GET', '/r', 'id', 'response') RETURNING id"
            ),
            {"p": project_id},
        ).scalar()

    yield engine, project_id, field_id, consumer_id

    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )


def add_hour(engine, field_id, consumer_id, start, count, sample_rate=1.0):
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text(
                "INSERT INTO usage_bucket"
                " (field_id, consumer_id, bucket_start, bucket_size, count, sample_rate, last_seen)"
                " VALUES (:f, :c, :b, 'hour', :n, :s, :b)"
            ),
            {"f": field_id, "c": consumer_id, "b": start, "n": count, "s": sample_rate},
        )


def buckets(engine, field_id):
    with engine.connect() as connection:
        return connection.execute(
            sqlalchemy.text(
                "SELECT bucket_size, bucket_start, count, sample_rate, last_seen"
                " FROM usage_bucket WHERE field_id = :f ORDER BY bucket_start"
            ),
            {"f": field_id},
        ).all()


def test_old_hours_become_one_day_row(scenario):
    engine, _, field_id, consumer_id = scenario
    day = NOW - timedelta(days=30)
    for hour in range(3):
        add_hour(engine, field_id, consumer_id, day.replace(hour=hour), 10)

    with Session(engine) as session:
        result = rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert result["hours_compacted"] >= 3
    assert len(rows) == 1
    assert rows[0].bucket_size == "day"
    assert rows[0].count == 30


def test_recent_hours_are_left_alone(scenario):
    engine, _, field_id, consumer_id = scenario
    add_hour(engine, field_id, consumer_id, NOW - timedelta(hours=2), 5)

    with Session(engine) as session:
        result = rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert result["hours_compacted"] == 0
    assert len(rows) == 1
    assert rows[0].bucket_size == "hour"


def test_last_seen_survives_the_rollup(scenario):
    engine, _, field_id, consumer_id = scenario
    day = NOW - timedelta(days=30)
    add_hour(engine, field_id, consumer_id, day.replace(hour=1), 5)
    add_hour(engine, field_id, consumer_id, day.replace(hour=9), 5)

    with Session(engine) as session:
        rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert rows[0].last_seen == day.replace(hour=9)


def test_sample_rate_is_count_weighted(scenario):
    engine, _, field_id, consumer_id = scenario
    day = NOW - timedelta(days=30)
    add_hour(engine, field_id, consumer_id, day.replace(hour=0), 900, sample_rate=1.0)
    add_hour(engine, field_id, consumer_id, day.replace(hour=1), 100, sample_rate=0.5)

    with Session(engine) as session:
        rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    # (900*1.0 + 100*0.5) / 1000 = 0.95, not the plain average of 0.75
    assert abs(rows[0].sample_rate - 0.95) < 0.001


def test_rollup_is_idempotent(scenario):
    engine, _, field_id, consumer_id = scenario
    day = NOW - timedelta(days=30)
    add_hour(engine, field_id, consumer_id, day.replace(hour=0), 10)

    with Session(engine) as session:
        rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()
    with Session(engine) as session:
        second = rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert second["hours_compacted"] == 0
    assert len(rows) == 1
    assert rows[0].count == 10


def test_separate_days_stay_separate(scenario):
    engine, _, field_id, consumer_id = scenario
    add_hour(engine, field_id, consumer_id, NOW - timedelta(days=30), 4)
    add_hour(engine, field_id, consumer_id, NOW - timedelta(days=29), 6)

    with Session(engine) as session:
        rollup_hours_to_days(session, rollup_after_days=7, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert len(rows) == 2
    assert sorted(row.count for row in rows) == [4, 6]


def test_purge_removes_rows_past_retention(scenario):
    engine, _, field_id, consumer_id = scenario
    add_hour(engine, field_id, consumer_id, NOW - timedelta(days=200), 1)
    add_hour(engine, field_id, consumer_id, NOW - timedelta(days=10), 1)

    with Session(engine) as session:
        result = purge_old_buckets(session, retain_days=90, now=NOW)
        session.commit()

    rows = buckets(engine, field_id)
    assert result["rows_purged"] >= 1
    assert len(rows) == 1


def test_purge_keeps_everything_inside_the_window(scenario):
    engine, _, field_id, consumer_id = scenario
    add_hour(engine, field_id, consumer_id, NOW - timedelta(days=10), 1)

    with Session(engine) as session:
        result = purge_old_buckets(session, retain_days=90, now=NOW)
        session.commit()

    assert result["rows_purged"] == 0
    assert len(buckets(engine, field_id)) == 1
