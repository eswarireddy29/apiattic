"""Drift and ghost detection. Pure-logic tests need no database."""

import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

import sqlalchemy  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from collector.database import DATABASE_URL, make_engine  # noqa: E402
from collector.diff import (  # noqa: E402
    FieldIdentity,
    classify,
    compare_project,
    diff_spec_versions,
    latest_spec_version,
)


def ident(path, route="/orders", method="GET"):
    return FieldIdentity(method=method, route=route, path=path)


def test_matched_fields_are_in_both():
    result = classify({ident("id")}, {ident("id")})
    assert result.matched == [ident("id")]
    assert result.drift == []
    assert result.ghost == []


def test_drift_is_observed_but_not_declared():
    result = classify(set(), {ident("secret_internal")})
    assert result.drift == [ident("secret_internal")]
    assert result.summary == {"matched": 0, "drift": 1, "ghost": 0, "unobservable": 0}


def test_ghost_is_declared_but_not_observed():
    result = classify({ident("promised_field")}, set())
    assert result.ghost == [ident("promised_field")]


def test_same_path_on_different_routes_is_not_a_match():
    declared = {ident("id", route="/orders")}
    observed = {ident("id", route="/customers/{customer_id}")}
    result = classify(declared, observed)
    assert result.matched == []
    assert len(result.drift) == 1
    assert len(result.ghost) == 1


def test_same_path_with_different_method_is_not_a_match():
    result = classify({ident("id", method="GET")}, {ident("id", method="POST")})
    assert result.matched == []


def test_results_are_sorted_for_stable_output():
    observed = {ident("z"), ident("a"), ident("m")}
    assert [i.path for i in classify(set(), observed).drift] == ["a", "m", "z"]


def test_empty_comparison_is_empty():
    assert classify(set(), set()).summary == {
        "matched": 0, "drift": 0, "ghost": 0, "unobservable": 0,
    }


def test_request_body_fields_are_unobservable_not_ghosts():
    declared = {ident("body.customer_id"), ident("promised")}
    result = classify(declared, set())
    assert [i.path for i in result.ghost] == ["promised"]
    assert [i.path for i in result.unobservable] == ["body.customer_id"]


def test_summary_counts_all_four_groups():
    declared = {ident("a"), ident("body.b")}
    observed = {ident("a"), ident("c")}
    assert classify(declared, observed).summary == {
        "matched": 1,
        "drift": 1,
        "ghost": 0,
        "unobservable": 1,
    }
# --- database-backed tests -------------------------------------------------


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
def project():
    engine = engine_or_skip()
    with engine.begin() as connection:
        project_id = connection.execute(
            sqlalchemy.text("INSERT INTO project (name) VALUES (:n) RETURNING id"),
            {"n": f"diff-{uuid.uuid4().hex[:8]}"},
        ).scalar()
    yield engine, project_id
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("DELETE FROM project WHERE id = :p"), {"p": project_id}
        )


def add_spec(engine, project_id, checksum, paths):
    with engine.begin() as connection:
        version_id = connection.execute(
            sqlalchemy.text(
                "INSERT INTO spec_version (project_id, checksum, source, raw)"
                " VALUES (:p, :c, 'test', '{}') RETURNING id"
            ),
            {"p": project_id, "c": checksum},
        ).scalar()
        for path in paths:
            connection.execute(
                sqlalchemy.text(
                    "INSERT INTO spec_field"
                    " (spec_version_id, method, route, path, deprecated)"
                    " VALUES (:v, 'GET', '/orders', :path, false)"
                ),
                {"v": version_id, "path": path},
            )
    return version_id


def add_observed(engine, project_id, paths):
    with engine.begin() as connection:
        for path in paths:
            connection.execute(
                sqlalchemy.text(
                    "INSERT INTO field (project_id, method, route, path, signal_type)"
                    " VALUES (:p, 'GET', '/orders', :path, 'response')"
                ),
                {"p": project_id, "path": path},
            )


def test_compare_project_reports_all_three_groups(project):
    engine, project_id = project
    add_spec(engine, project_id, uuid.uuid4().hex, ["id", "total", "promised"])
    add_observed(engine, project_id, ["id", "total", "undeclared_extra"])

    with Session(engine) as session:
        result = compare_project(session, project_id)

    assert {i.path for i in result.matched} == {"id", "total"}
    assert [i.path for i in result.drift] == ["undeclared_extra"]
    assert [i.path for i in result.ghost] == ["promised"]


def test_compare_project_without_a_spec_raises(project):
    engine, project_id = project
    with Session(engine) as session:
        with pytest.raises(ValueError):
            compare_project(session, project_id)


def test_latest_spec_version_wins(project):
    engine, project_id = project
    add_spec(engine, project_id, uuid.uuid4().hex, ["old_only"])
    newer = add_spec(engine, project_id, uuid.uuid4().hex, ["new_only"])

    with Session(engine) as session:
        assert latest_spec_version(session, project_id) == newer


def test_diff_between_spec_versions(project):
    engine, project_id = project
    old = add_spec(engine, project_id, uuid.uuid4().hex, ["id", "total", "legacy"])
    new = add_spec(engine, project_id, uuid.uuid4().hex, ["id", "total", "shiny"])

    with Session(engine) as session:
        changes = diff_spec_versions(session, old, new)

    assert [i.path for i in changes["removed"]] == ["legacy"]
    assert [i.path for i in changes["added"]] == ["shiny"]
    assert changes["unchanged"] ==2
