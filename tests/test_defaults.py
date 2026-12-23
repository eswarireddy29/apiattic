"""The database, not just the ORM, must supply these defaults.

A Python-side default only applies to writes that go through SQLAlchemy. These
tests ask PostgreSQL itself what it would do, by reading information_schema.
"""

import pytest
from sqlalchemy import text

CASES = [
    ("spec_field", "deprecated", "false"),
    ("usage_bucket", "bucket_size", "hour"),
    ("usage_bucket", "count", "0"),
    ("usage_bucket", "sample_rate", "1.0"),
    ("spec_version", "source", "manual"),
    ("verdict", "confidence", "0.0"),
]


@pytest.mark.parametrize("table, column, expected", CASES)
def test_column_has_a_server_side_default(db_session, table, column, expected):
    found = db_session.execute(
        text(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_name = :t AND column_name = :c"
        ),
        {"t": table, "c": column},
    ).scalar()

    assert found is not None, f"{table}.{column} has no database-level default"
    assert expected in found, (
        f"{table}.{column} defaults to {found}, expected {expected}"
    )
