"""Database connection pool.

A pool keeps a few connections open and lends them to requests, which is
much faster than opening a new connection for every request.
"""

from collections.abc import Iterator

import psycopg
from fastapi import Request
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def create_pool(conninfo: str) -> ConnectionPool:
    """Create the pool without blocking startup.

    open=True with wait=False means the app starts even if the database
    is still booting (common with docker compose); connections are made
    in the background and GET /health reports when it is unreachable.
    row_factory=dict_row returns each row as a dict: {"id": 1, ...}.
    """
    pool = ConnectionPool(
        conninfo,
        min_size=1,
        max_size=10,
        timeout=3,  # seconds a request waits for a free connection
        kwargs={"row_factory": dict_row},
        open=False,
    )
    pool.open(wait=False)
    return pool


def get_conn(request: Request) -> Iterator[psycopg.Connection]:
    """FastAPI dependency: borrow a connection for one request.

    `with pool.connection()` commits if the request finishes normally and
    rolls back if an exception escapes, then returns the connection.
    """
    pool: ConnectionPool = request.app.state.pool
    with pool.connection() as conn:
        yield conn
