"""All SQL lives here, so the route handlers read like plain English.

Every query uses %s placeholders: psycopg sends the values separately
from the SQL text, which makes SQL injection impossible.
"""

from decimal import Decimal

import psycopg

# Columns returned for a transfer, shared by every query below.
TRANSFER_COLUMNS = """
    id, customer_id, recipient_id, amount, fee, total, status, created_at, updated_at
"""


def customer_exists(conn: psycopg.Connection, customer_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM customers WHERE id = %s", (customer_id,)
    ).fetchone()
    return row is not None


def list_customers(conn: psycopg.Connection) -> list[dict]:
    return conn.execute(
        "SELECT id, full_name FROM customers ORDER BY full_name"
    ).fetchall()


def list_recipients(conn: psycopg.Connection, customer_id: int) -> list[dict]:
    """The recipients a customer has saved, alphabetically."""
    return conn.execute(
        """
        SELECT id, customer_id, full_name, country
        FROM recipients
        WHERE customer_id = %s
        ORDER BY full_name
        """,
        (customer_id,),
    ).fetchall()


def get_recipient_owner(conn: psycopg.Connection, recipient_id: int) -> int | None:
    """Return the id of the customer who saved this recipient, or None."""
    row = conn.execute(
        "SELECT customer_id FROM recipients WHERE id = %s", (recipient_id,)
    ).fetchone()
    return row["customer_id"] if row else None


def insert_transfer(
    conn: psycopg.Connection,
    customer_id: int,
    recipient_id: int,
    amount: Decimal,
    fee: Decimal,
    total: Decimal,
) -> dict:
    """Save a new PENDING transfer and return the stored row."""
    return conn.execute(
        f"""
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, %s, %s, %s, 'PENDING')
        RETURNING {TRANSFER_COLUMNS}
        """,
        (customer_id, recipient_id, amount, fee, total),
    ).fetchone()


def get_transfer(conn: psycopg.Connection, transfer_id: int) -> dict | None:
    return conn.execute(
        f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE id = %s", (transfer_id,)
    ).fetchone()


def cancel_pending_transfer(conn: psycopg.Connection, transfer_id: int) -> dict | None:
    """Cancel the transfer only if it is still PENDING.

    The status check is inside the UPDATE itself, so it is atomic: if two
    requests (say "cancel" and "mark paid") race, only one can win. A
    separate SELECT-then-UPDATE could cancel a transfer that was paid in
    between. Returns None if nothing was updated.
    """
    return conn.execute(
        f"""
        UPDATE transfers
        SET status = 'CANCELLED', updated_at = now()
        WHERE id = %s AND status = 'PENDING'
        RETURNING {TRANSFER_COLUMNS}
        """,
        (transfer_id,),
    ).fetchone()


def list_customer_transfers(
    conn: psycopg.Connection, customer_id: int, status: str | None
) -> list[dict]:
    """A customer's transfers, newest first, optionally filtered by status.

    "%s IS NULL OR status = %s" lets one query handle both cases: with no
    filter the first part is true for every row. id DESC breaks ties when
    two transfers share the same created_at, so the order is stable.
    """
    return conn.execute(
        f"""
        SELECT {TRANSFER_COLUMNS}
        FROM transfers
        WHERE customer_id = %s
          AND (%s::text IS NULL OR status = %s)
        ORDER BY created_at DESC, id DESC
        """,
        (customer_id, status, status),
    ).fetchall()
