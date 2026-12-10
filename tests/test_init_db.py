"""app.init_db only fills an empty database and never wipes data."""

import psycopg

from app.init_db import init_db


def test_init_db_fills_empty_database(test_settings):
    with psycopg.connect(test_settings.conninfo, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS transfers, recipients, customers")

    assert init_db(test_settings.conninfo) is True

    with psycopg.connect(test_settings.conninfo) as conn:
        assert conn.execute("SELECT count(*) FROM transfers").fetchone()[0] == 12


def test_init_db_leaves_existing_data_alone(client, test_settings):
    client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": 100})

    assert init_db(test_settings.conninfo) is False

    with psycopg.connect(test_settings.conninfo) as conn:
        assert conn.execute("SELECT count(*) FROM transfers").fetchone()[0] == 13
