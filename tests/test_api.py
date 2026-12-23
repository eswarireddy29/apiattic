"""Verdict and check API tests. Skip when no database is reachable."""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

import sqlalchemy  # noqa: E402

from collector.database import DATABASE_URL, make_engine  # noqa: E402
from collector.security import generate_api_key, hash_api_key  # noqa: E402

BUCKET = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)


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
def api():
    """A project with one in-use field and one dead field."""
    from fastapi.testclient import TestClient

    from collector.main import app

    engine = engine_or_skip()
    key = generate_api_key()

    with engine.begin() as cx:
        project_id = cx.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"api-{uuid.uuid4().hex[:8]}"},
        ).scalar()
        cx.execute(
            sqlalchemy.text(
                "INSERT INTO api_key (project_id, key_hash, label)"
                " VALUES (:p, :h, 'test')"
            ),
            {"p": project_id, "h": hash_api_key(key)},
        )
        consumer_id = cx.execute(
            sqlalchemy.text(
                "INSERT INTO consumer (project_id, name) VALUES (:p, 'c1') RETURNING id"
            ),
            {"p": project_id},
        ).scalar()

        def add_field(path, signal_type):
            return cx.execute(
                sqlalchemy.text(
                    "INSERT INTO field (project_id, method, route, path, signal_type)"
                    " VALUES (:p, 'GET', '/t', :path, :st) RETURNING id"
                ),
                {"p": project_id, "path": path, "st": signal_type},
            ).scalar()

        def add_usage(field_id, count):
            cx.execute(
                sqlalchemy.text(
                    "INSERT INTO usage_bucket (field_id, consumer_id, bucket_start,"
                    " bucket_size, count, sample_rate, last_seen)"
                    " VALUES (:f, :c, :b, 'hour', :n, 1.0, :b)"
                ),
                {"f": field_id, "c": consumer_id, "b": BUCKET, "n": count},
            )

        add_usage(add_field("id", "request"), 20)
        add_usage(add_field("id", "response"), 100)
        add_field("ghost_field", "response")  # declared shape, never used

    yield TestClient(app), key, project_id

    with engine.begin() as cx:
        cx.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )


def auth(key):
    return {"X-API-Key": key}


def test_summary_requires_a_key(api):
    client, _, _ = api
    assert client.get("/v1/summary").status_code == 401


def test_summary_counts_verdicts(api):
    client, key, _ = api
    body = client.get(
        "/v1/summary", params={"window_days": 365}, headers=auth(key)
    ).json()
    assert body["fields"] >= 2
    assert "verdicts" in body


def test_fields_lists_usage(api):
    client, key, _ = api
    rows = client.get("/v1/fields", headers=auth(key)).json()
    paths = {row["path"] for row in rows}
    assert {"id", "ghost_field"} <= paths
    top = next(row for row in rows if row["path"] == "id")
    assert top["total_count"] >= 100


def test_fields_filters_by_signal_type(api):
    client, key, _ = api
    rows = client.get(
        "/v1/fields", params={"signal_type": "request"}, headers=auth(key)
    ).json()
    assert rows and all(row["signal_type"] == "request" for row in rows)


def test_fields_respects_limit(api):
    client, key, _ = api
    rows = client.get("/v1/fields", params={"limit": 1}, headers=auth(key)).json()
    assert len(rows) == 1


def test_verdicts_returns_evidence(api):
    client, key, _ = api
    rows = client.get(
        "/v1/verdicts", params={"window_days": 365}, headers=auth(key)
    ).json()
    assert rows
    assert "evidence" in rows[0]
    assert "detection_power" in rows[0]["evidence"]


def test_verdicts_safe_only_filter(api):
    client, key, _ = api
    rows = client.get(
        "/v1/verdicts",
        params={"window_days": 365, "safe_only": True},
        headers=auth(key),
    ).json()
    assert all(row["safe_to_remove"] for row in rows)


def test_check_blocks_a_field_in_use(api):
    client, key, _ = api
    body = client.post(
        "/v1/check",
        json={
            "removed": [{"method": "GET", "route": "/t", "path": "id"}],
            "window_days": 365,
        },
        headers=auth(key),
    ).json()
    assert body["blocked"] is True
    assert body["blocking"][0]["verdict"] == "in-use"


def test_check_allows_a_dead_field(api):
    client, key, _ = api
    response = client.post(
        "/v1/check",
        json={
            "removed": [{"method": "GET", "route": "/t", "path": "ghost_field"}],
            "window_days": 365,
        },
        headers=auth(key),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["blocked"] is False
    assert body["allowed"][0]["safe_to_remove"] is True


def test_check_fails_closed_on_an_unknown_field(api):
    client, key, _ = api
    body = client.post(
        "/v1/check",
        json={"removed": [{"method": "GET", "route": "/t", "path": "never_seen"}]},
        headers=auth(key),
    ).json()
    assert body["blocked"] is True
    assert body["blocking"][0]["verdict"] == "unknown"


def test_check_returns_200_even_when_blocking(api):
    client, key, _ = api
    response = client.post(
        "/v1/check",
        json={
            "removed": [{"method": "GET", "route": "/t", "path": "id"}],
            "window_days": 365,
        },
        headers=auth(key),
    )
    assert response.status_code == 200


def test_check_rejects_an_empty_list(api):
    client, key, _ = api
    response = client.post("/v1/check", json={"removed": []}, headers=auth(key))
    assert response.status_code == 422


def test_cors_allows_the_dashboard_origin(api):
    client, key, _ = api
    response = client.get(
        "/v1/summary",
        params={"window_days": 365},
        headers={**auth(key), "Origin": "http://localhost:5173"},
    )
    assert (
        response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    )


def test_cors_rejects_an_unknown_origin(api):
    client, key, _ = api
    response = client.get(
        "/v1/summary",
        params={"window_days": 365},
        headers={**auth(key), "Origin": "http://evil.example"},
    )
    assert "access-control-allow-origin" not in response.head       ers
