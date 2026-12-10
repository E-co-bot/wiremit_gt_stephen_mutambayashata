"""Load the schema and sample data into an EMPTY database.

Used when deploying somewhere without docker compose (e.g. Vercel with a
hosted Postgres), where nothing runs db/schema.sql for us:

    python -m app.init_db

It is safe to run on every deploy: if the tables already exist it does
nothing, so real data is never dropped (schema.sql starts with DROP TABLE).
"""

import os
from pathlib import Path

import psycopg

from app.config import load_settings

DB_DIR = Path(__file__).resolve().parent.parent / "db"


def init_db(conninfo: str) -> bool:
    """Create tables and sample data if missing. Returns True if it did."""
    with psycopg.connect(conninfo, autocommit=True) as conn:
        # to_regclass returns NULL when the table does not exist.
        exists = conn.execute("SELECT to_regclass('customers') IS NOT NULL").fetchone()[0]
        if exists:
            return False
        sql = (DB_DIR / "schema.sql").read_text() + (DB_DIR / "seed.sql").read_text()
        conn.execute("SET client_min_messages = warning")  # hide DROP notices
        conn.execute(sql)
        return True


if __name__ == "__main__":
    if not (os.getenv("DATABASE_URL") or os.getenv("DB_HOST")):
        # e.g. a build with no database attached yet: skip, don't fail.
        print("init_db: no database configured, skipping")
    elif init_db(load_settings().conninfo):
        print("init_db: created tables and loaded sample data")
    else:
        print("init_db: tables already exist, nothing to do")
