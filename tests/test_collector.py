"""Collector service tests. Skip when no database is reachable."""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.database import DATABASE_URL, make_engine  # noqa: E402
from collector.security import generate_api_key, hash_api_key  # noqa: E402

FIXED_EPOCH = datetime(2026, 12, 3, 10, 30, tzinfo=timezone.utc).timestamp()
HOUR_START = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)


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


@pytest.fixture
def client_and_key():
    import sqlalchemy
    from fastapi.testclient import TestClient

    from collector.main import app

    engine = engine_or_skip()
    key = generate_api_key()
    name = f"test-{uuid.uuid4().hex[:8]}"

    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": name},
        ).scalar()
        connection.execute(
            sqlalchemy.text(
                "INSERT INTO api_key (project_id, key_hash, label)"
                " VALUES (:p, :h, 'test')"
            ),
            {"p": project_id, "h": hash_api_key(key)},
        )

    yield TestClient(app), key, project_id, engine

    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )


def make_batch(batch_id=None, path="id", count=5, client_id="mobile-ios"):
    return {
        "batch_id": batch_id or uuid.uuid4().hex,
        "rows": [
            {
                "client_id": client_id,
                "method": "GET",
                "route": "/orders",
                "path": path,
                "signal_type": "response",
                "count": count,
                "first_seen": FIXED_EPOCH,
                "last_seen": FIXED_EPOCH,
                "sample_rate": 1.0,
            }
        ],
    }


def stored_count(engine, project_id, path):
    import sqlalchemy

    with engine.connect() as connection:
        return connection.execute(
            sqlalchemy.text(
                "SELECT COALESCE(SUM(u.count), 0) FROM usage_bucket u"
                " JOIN field f ON f.id = u.field_id"
                " WHERE f.project_id = :p AND f.path = :path"
            ),
            {"p": project_id, "path": path},
        ).scalar()


def test_health_needs_no_key():
    from fastapi.testclient import TestClient

    from collector.main import app

    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "collector"


def test_missing_key_is_rejected(client_and_key):
    client, _, _, _ = client_and_key
    assert client.post("/v1/ingest", json=make_batch()).status_code == 401


def test_invalid_key_is_rejected(client_and_key):
    client, _, _, _ = client_and_key
    response = client.post(
        "/v1/ingest", json=make_batch(), headers={"X-API-Key": "apiattic_wrong"}
    )
    assert response.status_code == 401


def test_valid_batch_is_stored(client_and_key):
    client, key, project_id, engine = client_and_key
    response = client.post(
        "/v1/ingest", json=make_batch(count=5), headers={"X-API-Key": key}
    )
    assert response.status_code == 200
    assert response.json() == {"status": "accepted", "rows_applied": 1}
    assert stored_count(engine, project_id, "id") == 5


def test_replayed_batch_id_is_not_counted_twice(client_and_key):
    client, key, project_id, engine = client_and_key
    batch = make_batch(count=5)

    first = client.post("/v1/ingest", json=batch, headers={"X-API-Key": key})
    second = client.post("/v1/ingest", json=batch, headers={"X-API-Key": key})

    assert first.json()["status"] == "accepted"
    assert second.json() == {"status": "duplicate", "rows_applied": 0}
    assert stored_count(engine, project_id, "id") == 5


def test_distinct_batches_accumulate(client_and_key):
    client, key, project_id, engine = client_and_key
    client.post("/v1/ingest", json=make_batch(count=5), headers={"X-API-Key": key})
    client.post("/v1/ingest", json=make_batch(count=3), headers={"X-API-Key": key})
    assert stored_count(engine, project_id, "id") == 8


def test_counts_land_in_the_right_hour_bucket(client_and_key):
    import sqlalchemy

    client, key, project_id, engine = client_and_key
    client.post("/v1/ingest", json=make_batch(), headers={"X-API-Key": key})

    with engine.connect() as connection:
        bucket_start = connection.execute(
            sqlalchemy.text(
                "SELECT u.bucket_start FROM usage_bucket u"
                " JOIN field f ON f.id = u.field_id WHERE f.project_id = :p"
            ),
            {"p": project_id},
        ).scalar()
    assert bucket_start == HOUR_START


def test_repeated_fields_create_one_field_row(client_and_key):
    import sqlalchemy

    client, key, project_id, engine = client_and_key
    for _ in range(3):
        client.post("/v1/ingest", json=make_batch(), headers={"X-API-Key": key})

    with engine.connect() as connection:
        field_rows = connection.execute(
            sqlalchemy.text("SELECT COUNT(*) FROM field WHERE project_id = :p"),
            {"p": project_id},
        ).scalar()
    assert field_rows == 1


def test_zero_count_is_rejected(client_and_key):
    client, key, _, _ = client_and_key
    response = client.post(
        "/v1/ingest", json=make_batch(count=0), headers={"X-API-Key": key}
    )
    assert response.status_code == 422


def test_unknown_signal_type_is_rejected(client_and_key):
    client, key, _, _ = client_and_key
    batch = make_batch()
    batch["rows"][0]["signal_type"] = "telepathy"
    response = client.post("/v1/ingest", json=batch, headers={"X-API-Key": key})
    assert response.status_code == 422


def test_empty_batch_is_rejected(client_and_key):
    client, key, _, _ = client_and_key
    batch = make_batch()
    batch["rows"] = []
    assert (
        client.post("/v1/ingest", json=batch, headers={"X-API-Key": key}).status_code
        == 422
    )


def test_revoked_key_is_rejected(client_and_key):
    import sqlalchemy

    client, key, project_id, engine = client_and_key
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text(
                "UPDATE api_key SET revoked_at = now() WHERE project_id = :p"
            ),
            {"p": project_id},
        )
    response = client.post("/v1/ingest", json=make_batch(), headers={"X-API-Key": key})
    assert response.status_code == 401
