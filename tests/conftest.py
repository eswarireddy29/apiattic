"""Shared test setup.

pytest imports conftest.py before any test module, so this runs before the demo
API is imported. Disabling the SDK here stops the test suite from starting a
real background flusher that tries to reach a collector which is not running.

It also provides the database fixtures. Every session handed out here runs
inside a transaction that is rolled back afterwards, so tests never leave rows
behind in the development database.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("APIATTIC_ENABLED", "0")

import pytest
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "collector"))

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "")


@pytest.fixture
def db_session():
    """A database session whose work is always rolled back."""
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
    session = Session(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def db_project_id(db_session):
    """An existing project id, or a freshly seeded one on an empty database."""
    from sqlalchemy import select

    from collector.models import Project

    existing = db_session.execute(select(Project.id)).scalars().first()
    if existing is not None:
        return existing

    project = Project(name="pytest-fixture-project")
    db_session.add(project)
    db_session.flush()
    return project.id
