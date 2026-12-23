"""API key revocation.

The authenticate dependency already filters on revoked_at being null. Nothing
proved it, and nothing could set it. These tests prove it; revoke_key.py sets it.
"""

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from collector.main import authenticate
from collector.models import ApiKey
from collector.security import generate_api_key, hash_api_key


def test_a_valid_key_authenticates(db_session, db_project_id):
    key = generate_api_key()
    db_session.add(
        ApiKey(project_id=db_project_id, key_hash=hash_api_key(key), label="pytest")
    )
    db_session.flush()

    assert authenticate(x_api_key=key, session=db_session) == db_project_id


def test_a_revoked_key_is_rejected(db_session, db_project_id):
    key = generate_api_key()
    row = ApiKey(project_id=db_project_id, key_hash=hash_api_key(key), label="pytest")
    db_session.add(row)
    db_session.flush()

    row.revoked_at = datetime.now(timezone.utc)
    db_session.flush()

    with pytest.raises(HTTPException) as error:
        authenticate(x_api_key=key, session=db_session)
    assert error.value.status_code == 401


def test_an_unknown_key_is_rejected(db_session, db_project_id):
    with pytest.raises(HTTPException) as error:
        authenticate(x_api_key="apiattic_this-key-was-never-issued", session=db_session)
    assert error.value.status_code == 401
