"""Tests for the two functions that write to the database.

Both were previously exercised only by the CLI scripts, so the suite never
proved the behaviour the record claims: that loading the same specification
twice is a no-op.

Every test runs inside a transaction that is rolled back afterwards, so the
development database is left exactly as it was found.
"""

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

from collector.openapi import flatten_spec, store_spec  # noqa: E402
from collector.verdict import store_verdicts  # noqa: E402

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "")


def make_spec(properties: dict) -> str:
    return json.dumps(
        {
            "openapi": "3.1.0",
            "paths": {
                "/widgets": {
                    "get": {
                        "responses": {
                            "200": {
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "type": "object",
                                            "properties": properties,
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
        }
    )


SPEC_ONE = make_spec({"id": {}, "name": {}})
SPEC_TWO = make_spec({"id": {}, "name": {}, "colour": {}})


@pytest.fixture
def session():
    """A session whose work is always rolled back."""
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL is not set")

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    try:
        engine = create_engine(DATABASE_URL)
        connection = engine.connect()
    except Exception as exc:
        pytest.skip(f"database not reachable: {exc}")

    transaction = connection.begin()
    db = Session(bind=connection)
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def observed(session):
    """An observed field to attach test rows to.

    Uses a real one when the database has traffic in it, and seeds a throwaway
    project and field when it does not — so these tests run on a fresh CI
    database rather than skipping there. Either way the transaction is rolled
    back, so nothing survives the test.
    """
    from sqlalchemy import select

    from collector.models import Field, Project

    row = session.execute(
        select(Field.project_id, Field.method, Field.route, Field.path)
    ).first()
    if row is not None:
        return row

    try:
        project = Project(name="pytest-fixture-project")
        session.add(project)
        session.flush()
        session.add(
            Field(
                project_id=project.id,
                method="GET",
                route="/widgets",
                path="id",
            )
        )
        session.flush()
    except Exception as exc:
        pytest.skip(f"could not seed a project: {exc}")

    return SimpleNamespace(
        project_id=project.id, method="GET", route="/widgets", path="id"
    )


def test_storing_a_specification_records_its_declared_fields(session, observed):
    result = store_spec(session, observed.project_id, SPEC_ONE, source="test")

    assert result["status"] == "stored"
    assert result["fields"] == len(flatten_spec(SPEC_ONE))
    assert result["spec_version_id"] is not None


def test_storing_the_same_specification_twice_is_a_no_op(session, observed):
    """The checksum identifies the document, so a re-upload changes nothing."""
    first = store_spec(session, observed.project_id, SPEC_ONE, source="test")
    second = store_spec(session, observed.project_id, SPEC_ONE, source="test")

    assert first["status"] == "stored"
    assert second["status"] == "unchanged"
    assert second["spec_version_id"] == first["spec_version_id"]
    assert second["fields"] == 0


def test_a_changed_specification_creates_a_new_version(session, observed):
    first = store_spec(session, observed.project_id, SPEC_ONE, source="test")
    second = store_spec(session, observed.project_id, SPEC_TWO, source="test")

    assert second["status"] == "stored"
    assert second["spec_version_id"] != first["spec_version_id"]
    assert second["fields"] == len(flatten_spec(SPEC_TWO))


def test_the_source_label_is_recorded(session, observed):
    from sqlalchemy import select

    from collector.models import SpecVersion

    result = store_spec(session, observed.project_id, SPEC_ONE, source="ci-test")
    source = session.execute(
        select(SpecVersion.source).where(SpecVersion.id == result["spec_version_id"])
    ).scalar()

    assert source == "ci-test"


def test_a_verdict_for_an_observed_field_is_stored(session, observed):
    verdict = SimpleNamespace(
        method=observed.method,
        route=observed.route,
        path=observed.path,
        verdict="dead",
        confidence=0.9,
        evidence={"note": "test"},
    )

    assert store_verdicts(session, observed.project_id, [verdict]) == 1


def test_a_verdict_for_a_field_never_observed_is_skipped(session, observed):
    """Declared-but-unobserved fields have no row to attach to, so they are
    reported to the caller but not stored."""
    ghost = SimpleNamespace(
        method=observed.method,
        route=observed.route,
        path="no.such.field.was.ever.seen",
        verdict="unobservable",
        confidence=0.0,
        evidence={},
    )
    real = SimpleNamespace(
        method=observed.method,
        route=observed.route,
        path=observed.path,
        verdict="dead",
        confidence=0.9,
        evidence={},
    )

    assert store_verdicts(session, observed.project_id, [ghost, real]) == 1
