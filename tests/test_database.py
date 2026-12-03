"""Database connectivity checks.

These skip rather than fail when no database is reachable, so the suite stays
green on a machine without PostgreSQL — including CI runners.
"""

import os

import pytest
from dotenv import load_dotenv

load_dotenv()

RAW_URL = os.getenv("DATABASE_URL", "")
# psycopg wants a plain postgresql:// URL; the +psycopg suffix is SQLAlchemy's.
PSYCOPG_URL = RAW_URL.replace("+psycopg", "")


def connect_or_skip():
    if not PSYCOPG_URL:
        pytest.skip("DATABASE_URL is not set")
    psycopg = pytest.importorskip("psycopg")
    try:
        return psycopg.connect(PSYCOPG_URL, connect_timeout=3)
    except Exception as exc:
        pytest.skip(f"database not reachable: {exc}")


def test_can_connect():
    with connect_or_skip() as connection:
        assert connection.closed == 0


def test_server_version_is_supported():
    with connect_or_skip() as connection:
        major = connection.info.server_version // 10000
        assert major >= 13, f"PostgreSQL 13 or newer required, found {major}"


def test_connected_to_the_apiattic_database():
    with connect_or_skip() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database();")
            assert cursor.fetchone()[0] == "apiattic"


def test_can_create_query_and_drop_a_table():
    with connect_or_skip() as connection:
        with connection.cursor() as cursor:
            cursor.execute("CREATE TEMP TABLE probe (id INT, label TEXT);")
            cursor.execute("INSERT INTO probe VALUES (1, 'ok'), (2, 'fine');")
            cursor.execute("SELECT label FROM probe WHERE id = 1;")
            assert cursor.fetchone()[0] == "ok"
            cursor.execute("SELECT COUNT(*) FROM probe;")
            assert cursor.fetchone()[0] == 2
