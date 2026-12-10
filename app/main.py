"""Wiremit transfers API (FastAPI).

Run locally with:  uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout

from app import repository
from app.config import Settings, load_settings
from app.db import create_pool, get_conn
from app.fees import calculate_fee
from app.schemas import (
    Customer,
    FeeQuote,
    Recipient,
    Transfer,
    TransferCreate,
    TransferStatus,
    check_amount,
)

# The web page (index.html, app.js, style.css) lives next to this file.
STATIC_DIR = Path(__file__).resolve().parent / "static"


class ApiError(Exception):
    """An expected error with an HTTP status and a message for the client."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests call this with their own settings."""
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Runs once at startup (before yield) and once at shutdown (after).
        app.state.pool = create_pool(settings.conninfo)
        yield
        app.state.pool.close()

    app = FastAPI(title="Wiremit transfers service", lifespan=lifespan)

    # ------------------------------------------------------------------
    # Error handling: every error response has the same JSON shape,
    #   {"error": "<message>"}  plus "details" for validation errors.
    # ------------------------------------------------------------------

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default is 422; the brief asks for 400 on invalid input.
        details = [
            {
                # loc is e.g. ("body", "amount") or ("query", "status"):
                # the last part names the field. It is not a name when the
                # whole body is wrong (e.g. broken JSON), so use None then.
                "field": err["loc"][-1] if isinstance(err["loc"][-1], str) and len(err["loc"]) > 1 else None,
                "message": err["msg"].removeprefix("Value error, "),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=400, content={"error": "Invalid request", "details": details}
        )

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    @app.get("/health")
    def health(request: Request):
        """{"status": "ok"} if the database answers, otherwise 503."""
        try:
            with request.app.state.pool.connection(timeout=2) as conn:
                conn.execute("SELECT 1")
        except (psycopg.Error, PoolTimeout):
            return JSONResponse(
                status_code=503,
                content={"status": "error", "error": "Database unreachable"},
            )
        return {"status": "ok"}

    @app.post("/transfers", status_code=201, response_model=Transfer)
    def create_transfer(body: TransferCreate, conn=Depends(get_conn)):
        # By now pydantic has checked the types and the amount range.
        if not repository.customer_exists(conn, body.customer_id):
            raise ApiError(400, f"Customer {body.customer_id} does not exist")

        owner_id = repository.get_recipient_owner(conn, body.recipient_id)
        if owner_id is None:
            raise ApiError(400, f"Recipient {body.recipient_id} does not exist")
        if owner_id != body.customer_id:
            raise ApiError(
                400,
                f"Recipient {body.recipient_id} does not belong to customer {body.customer_id}",
            )

        fee = calculate_fee(body.amount)
        total = body.amount + fee
        return repository.insert_transfer(
            conn, body.customer_id, body.recipient_id, body.amount, fee, total
        )

    @app.get("/transfers/{transfer_id}", response_model=Transfer)
    def get_transfer(transfer_id: int, conn=Depends(get_conn)):
        transfer = repository.get_transfer(conn, transfer_id)
        if transfer is None:
            raise ApiError(404, f"Transfer {transfer_id} not found")
        return transfer

    @app.patch("/transfers/{transfer_id}/cancel", response_model=Transfer)
    def cancel_transfer(transfer_id: int, conn=Depends(get_conn)):
        cancelled = repository.cancel_pending_transfer(conn, transfer_id)
        if cancelled is not None:
            return cancelled

        # Nothing was updated: either the transfer doesn't exist (404)
        # or it exists but is no longer PENDING (409 Conflict).
        existing = repository.get_transfer(conn, transfer_id)
        if existing is None:
            raise ApiError(404, f"Transfer {transfer_id} not found")
        raise ApiError(
            409,
            f"Only PENDING transfers can be cancelled; "
            f"transfer {transfer_id} is {existing['status']}",
        )

    @app.get("/customers/{customer_id}/transfers", response_model=list[Transfer])
    def list_customer_transfers(
        customer_id: int,
        status: TransferStatus | None = None,  # optional ?status=PAID filter
        conn=Depends(get_conn),
    ):
        if not repository.customer_exists(conn, customer_id):
            raise ApiError(404, f"Customer {customer_id} not found")
        return repository.list_customer_transfers(
            conn, customer_id, status.value if status else None
        )

    # ------------------------------------------------------------------
    # Small read-only endpoints that the web page uses to fill its forms
    # ------------------------------------------------------------------

    @app.get("/customers", response_model=list[Customer])
    def list_customers(conn=Depends(get_conn)):
        return repository.list_customers(conn)

    @app.get("/customers/{customer_id}/recipients", response_model=list[Recipient])
    def list_recipients(customer_id: int, conn=Depends(get_conn)):
        if not repository.customer_exists(conn, customer_id):
            raise ApiError(404, f"Customer {customer_id} not found")
        return repository.list_recipients(conn, customer_id)

    @app.get("/fees", response_model=FeeQuote)
    def quote_fee(amount: Decimal):
        """Fee preview for the web page, e.g. /fees?amount=66.67.

        The page asks the server instead of doing the maths in
        JavaScript, so there is only ONE fee implementation (app/fees.py)
        and JavaScript's float numbers never touch money.
        """
        try:
            amount = check_amount(amount)
        except ValueError as error:
            raise ApiError(400, str(error))
        fee = calculate_fee(amount)
        return {"amount": amount, "fee": fee, "total": amount + fee}

    # ------------------------------------------------------------------
    # The web page. Mounted LAST so the API routes above take priority;
    # anything else under / is served from app/static (html=True makes
    # / return index.html).
    # ------------------------------------------------------------------
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="web")

    return app


# The app object uvicorn serves (reads settings from the environment).
app = create_app()
