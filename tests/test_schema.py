"""Schema tests. Skip when no database is reachable."""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.database import DATABASE_URL, make_engine  # noqa: E402


def engine_or_skip():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL is not set")
    sqlalchemy = pytest.importorskip("sqlalchemy")
    try:
        engine = make_engine()
        with engine.connect() as connection:
            connection.execute(sqlalchemy.text("SELECT 1"))
        return engine
    except Exception as exc:
        pytest.skip(f"database not reachable: {exc}")


EXPECTED_TABLES = {
    "project",
    "api_key",
    "consumer",
    "field",
    "usage_bucket",
    "ingest_batch",
    "spec_version",
    "spec_field",
    "verdict",
    "alembic_version",
}


def test_all_tables_exist():
    import sqlalchemy

    engine = engine_or_skip()
    found = set(sqlalchemy.inspect(engine).get_table_names())
    assert EXPECTED_TABLES.issubset(found), EXPECTED_TABLES - found


def test_migration_has_been_applied():
    import sqlalchemy

    engine = engine_or_skip()
    with engine.connect() as connection:
        version = connection.execute(
            sqlalchemy.text("SELECT version_num FROM alembic_version")
        ).scalar()
    assert version


def test_usage_bucket_is_indexed_on_bucket_start():
    import sqlalchemy

    engine = engine_or_skip()
    indexes = sqlalchemy.inspect(engine).get_indexes("usage_bucket")
    indexed_columns = {column for index in indexes for column in index["column_names"]}
    assert "bucket_start" in indexed_columns


def test_project_name_must_be_unique():
    import sqlalchemy

    engine = engine_or_skip()
    name = f"probe-{uuid.uuid4().hex[:8]}"
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n)"), {"n": name}
        )
    with pytest.raises(Exception):
        with engine.begin() as connection:
            connection.execute(
                sqlalchemy.text("INSERT INTO project (name) VALUES (:n)"), {"n": name}
            )
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE name = :n"), {"n": name}
        )


def test_foreign_key_rejects_an_unknown_project():
    import sqlalchemy

    engine = engine_or_skip()
    with pytest.raises(Exception):
        with engine.begin() as connection:
            connection.execute(
                sqlalchemy.text(
                    "INSERT INTO consumer (project_id, name) VALUES (999999, 'ghost')"
                )
            )


def test_usage_bucket_rejects_a_duplicate_grouping():
    import sqlalchemy

    engine = engine_or_skip()
    suffix = uuid.uuid4().hex[:8]
    bucket_start = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)

    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"probe-{suffix}"},
        ).scalar()
        consumer_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO consumer (project_id, name) VALUES (:p, :n) RETURNING id"
            ),
            {"p": project_id, "n": "probe-client"},
        ).scalar()
        field_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO field (project_id, method, route, path, signal_type)"
                " VALUES (:p, 'GET', '/probe', 'id', 'response') RETURNING id"
            ),
            {"p": project_id},
        ).scalar()
        connection.execute(
            sqlalchemy.text(
                "INSERT INTO usage_bucket"
                " (field_id, consumer_id, bucket_start, bucket_size, count, sample_rate)"
                " VALUES (:f, :c, :b, 'hour', 1, 1.0)"
            ),
            {"f": field_id, "c": consumer_id, "b": bucket_start},
        )

    with pytest.raises(Exception):
        with engine.begin() as connection:
            connection.execute(
                sqlalchemy.text(
                    "INSERT INTO usage_bucket"
                    " (field_id, consumer_id, bucket_start, bucket_size, count, sample_rate)"
                    " VALUES (:f, :c, :b, 'hour', 1, 1.0)"
                ),
                {"f": field_id, "c": consumer_id, "b": bucket_start},
            )

    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )


def test_deleting_a_project_cascades_to_its_fields():
    import sqlalchemy

    engine = engine_or_skip()
    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"probe-{uuid.uuid4().hex[:8]}"},
        ).scalar()
        connection.execute(
            sqlalchemy.text(
                "INSERT INTO field (project_id, method, route, path, signal_type)"
                " VALUES (:p, 'GET', '/probe', 'id', 'response')"
            ),
            {"p": project_id},
        )
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )
        remaining = connection.execute(
            sqlalchemy.text("SELECT COUNT(*) FROM field WHERE project_id = :p"),
            {"p": project_id},
        ).scalar()
    assert remaining == 0


def test_verdict_evidence_round_trips_as_json():
    import sqlalchemy

    engine = engine_or_skip()
    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"probe-{uuid.uuid4().hex[:8]}"},
        ).scalar()
        field_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO field (project_id, method, route, path, signal_type)"
                " VALUES (:p, 'GET', '/probe', 'id', 'response') RETURNING id"
            ),
            {"p": project_id},
        ).scalar()
        connection.execute(
            sqlalchemy.text(
                "INSERT INTO verdict (field_id, verdict, confidence, evidence)"
                " VALUES (:f, 'dead', 0.9, '{\"observed\": 0, \"window_days\": 14}')"
            ),
            {"f": field_id},
        )
        evidence = connection.execute(
            sqlalchemy.text("SELECT evidence FROM verdict WHERE field_id = :f"),
            {"f": field_id},
        ).scalar()
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )

    assert evidence["window_days"] == 14
