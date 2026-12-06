"""Database connection plumbing for the collector.

The URL comes from the project's .env file, found relative to this file so it
works no matter which directory a command is run from.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")


class Base(DeclarativeBase):
    """Every table class inherits from this; it collects their definitions."""


def make_engine(url: str | None = None):
    """Create a database engine.

    pool_pre_ping checks a pooled connection is still alive before handing it
    out, which avoids errors after the database restarts or a connection times
    out.
    """
    return create_engine(url or DATABASE_URL, pool_pre_ping=True, future=True)


engine = make_engine() if DATABASE_URL else None
SessionLocal = (
    sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    if engine
    else None
)
