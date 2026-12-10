"""Request and response shapes, with validation (pydantic).

JSON uses camelCase (customerId) as in the brief; Python uses snake_case.
Money is returned as a string such as "66.67" so no client turns it into
an inexact float by accident.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from pydantic.alias_generators import to_camel

MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
CENT = Decimal("0.01")

# A database id: a real JSON integer (not "5", not true), 1 or more.
Id = Annotated[StrictInt, Field(gt=0)]


def check_amount(value: Decimal) -> Decimal:
    """Shared amount rule, used by POST /transfers and GET /fees.

    Raises ValueError with a message the client can show as-is.
    """
    if value != value.quantize(CENT):
        raise ValueError("amount must have at most 2 decimal places (whole cents)")
    if not MIN_AMOUNT <= value <= MAX_AMOUNT:
        raise ValueError("amount must be between 10.00 and 1000.00 USD")
    return value.quantize(CENT)  # store as e.g. 50.00, not 50


class TransferStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class CamelModel(BaseModel):
    """Base model: snake_case in Python, camelCase in JSON."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class TransferCreate(CamelModel):
    """Body of POST /transfers."""

    # extra="forbid": unknown fields (e.g. a typo like "ammount") are an
    # error instead of being silently ignored.
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=False, extra="forbid"
    )

    customer_id: Id
    recipient_id: Id
    # Accepts a JSON number (66.67) or string ("66.67"). pydantic reads
    # JSON numbers straight into Decimal, so no float is ever involved.
    amount: Decimal

    @field_validator("amount")
    @classmethod
    def amount_in_range_and_whole_cents(cls, value: Decimal) -> Decimal:
        return check_amount(value)


class Transfer(CamelModel):
    """A transfer as returned by the API."""

    id: int
    customer_id: int
    recipient_id: int
    amount: Decimal
    fee: Decimal
    total: Decimal
    currency: str = "USD"
    status: TransferStatus
    created_at: datetime
    updated_at: datetime


class Customer(CamelModel):
    id: int
    full_name: str


class Recipient(CamelModel):
    id: int
    customer_id: int
    full_name: str
    country: str


class FeeQuote(CamelModel):
    """What a transfer of this amount would cost (nothing is saved)."""

    amount: Decimal
    fee: Decimal
    total: Decimal
    currency: str = "USD"
