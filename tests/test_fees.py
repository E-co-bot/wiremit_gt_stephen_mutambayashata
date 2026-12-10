"""Unit tests for calculate_fee: no database or web server needed."""

from decimal import Decimal

import pytest

from app.fees import calculate_fee


# The expected results table from the brief, plus a few extra edge cases.
@pytest.mark.parametrize(
    ("amount", "expected_fee"),
    [
        # --- table from the brief ---
        ("10.00", "2.00"),  # 3% = 0.30   -> minimum applies
        ("50.00", "2.00"),  # 3% = 1.50   -> minimum applies
        ("66.67", "2.00"),  # 3% = 2.0001 -> rounds to 2.00
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
        # --- extra edge cases ---
        ("66.66", "2.00"),  # 3% = 1.9998 -> rounds to 2.00
        ("66.84", "2.01"),  # 3% = 2.0052 -> rounds to 2.01 (cents kept)
        ("66.83", "2.00"),  # 3% = 2.0049 -> rounds down to 2.00
        ("69.50", "2.09"),  # 3% = 2.085  -> half rounds UP (banker's gives 2.08)
        ("999.99", "30.00"),  # 3% = 29.9997 -> 30.00
        ("123.45", "3.70"),  # 3% = 3.7035 -> 3.70
    ],
)
def test_calculate_fee(amount, expected_fee):
    fee = calculate_fee(Decimal(amount))

    assert fee == Decimal(expected_fee)
    # The result is always expressed in whole cents (2 decimal places).
    assert fee.as_tuple().exponent == -2


def test_fee_is_a_decimal():
    assert isinstance(calculate_fee(Decimal("100.00")), Decimal)


def test_accepts_int_and_string():
    assert calculate_fee(100) == Decimal("3.00")
    assert calculate_fee("100.00") == Decimal("3.00")


def test_rejects_float():
    with pytest.raises(TypeError):
        calculate_fee(100.0)


def test_total_is_amount_plus_fee():
    amount = Decimal("250.00")
    assert amount + calculate_fee(amount) == Decimal("257.50")
