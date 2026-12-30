"""Read-only keys may read, and must not write."""

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from collector import main
from collector.main import authenticate, require_write_access
from collector.models import ApiKey
from collector.security import generate_api_key, hash_api_key


def add_key(session, project_id, *, read_only):
    key = generate_api_key()
    session.add(
        ApiKey(
            project_id=project_id,
            key_hash=hash_api_key(key),
            label="pytest",
            read_only=read_only,
        )
    )
    session.flush()
    return key


def test_read_only_defaults_to_false_in_the_database(db_session):
    found = db_session.execute(
        text(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_name = 'api_key' AND column_name = 'read_only'"
        )
    ).scalar()
    assert found is not None
    assert "false" in found


def test_a_normal_key_has_write_access(db_session, db_project_id):
    key = add_key(db_session, db_project_id, read_only=False)
    assert require_write_access(x_api_key=key, session=db_session) == db_project_id


def test_a_read_only_key_is_refused_write_access(db_session, db_project_id):
    key = add_key(db_session, db_project_id, read_only=True)

    with pytest.raises(HTTPException) as error:
        require_write_access(x_api_key=key, session=db_session)

    assert error.value.status_code == 403


def test_a_read_only_key_can_still_authenticate_for_reads(db_session, db_project_id):
    key = add_key(db_session, db_project_id, read_only=True)
    assert authenticate(x_api_key=key, session=db_session) == db_project_id
