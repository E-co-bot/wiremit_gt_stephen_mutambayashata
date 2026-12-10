"""Shared test fixtures.

API tests run against a real PostgreSQL database (not a mock), so they
also prove the SQL and the constraints work. They use a SEPARATE
database (wiremit_test by default) because every test wipes it.
"""

import dataclasses
import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import load_settings
from app.main import create_app

DB_DIR = Path(__file__).resolve().parent.parent / "db"


@pytest.fixture(scope="session")
def test_settings():
    # Same DB_* variables as the app, but always the test database name.
    # DATABASE_URL is ignored on purpose: it may point at a real hosted
    # database, and these tests wipe whatever database they use.
    return dataclasses.replace(
        load_settings(),
        db_name=os.getenv("TEST_DB_NAME", "wiremit_test"),
        database_url=None,
    )


@pytest.fixture(scope="session")
def app_client(test_settings):
    """One app + HTTP client for the whole test run (calls the app
    in-process, no real server needed)."""
    with TestClient(create_app(test_settings)) as test_client:
        yield test_client


@pytest.fixture
def client(app_client, test_settings):
    """What each API test uses: the client, on a freshly reset database.

    The schema is rebuilt and the sample data reloaded before EVERY test,
    so each test starts from the same known state and tests cannot affect
    each other.
    """
    sql = (DB_DIR / "schema.sql").read_text() + (DB_DIR / "seed.sql").read_text()
    with psycopg.connect(test_settings.conninfo, autocommit=True) as conn:
        conn.execute("SET client_min_messages = warning")  # hide DROP notices
        conn.execute(sql)
    return app_client
