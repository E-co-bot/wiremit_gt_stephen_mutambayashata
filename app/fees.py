"""Fee calculation for Wiremit transfers.

Rule from the brief: the fee is 3% of the amount, with a minimum fee of
USD 2.00. Money is always rounded to whole cents.

The original (buggy) version was:

    def calculate_fee(amount):
        fee = amount * 0.3        # bug 1: 0.3 is 30%, not 3%
        if fee < 2:
            fee == 2              # bug 2: '==' compares, it does not assign
        return round(fee)         # bug 3: rounds to whole dollars, not cents
                                  # bug 4: uses float, which cannot store
                                  #        most cent values exactly

This version fixes all four by using Decimal for exact money arithmetic.
"""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")  # 3%
MINIMUM_FEE = Decimal("2.00")  # USD
CENT = Decimal("0.01")  # rounding step: whole cents


def calculate_fee(amount: Decimal) -> Decimal:
    """Return the Wiremit fee for a transfer amount (USD), in whole cents.

    Raises TypeError for floats: a float like 66.67 is really
    66.6700000000000017053025658242404460906982421875, so money must
    arrive as a Decimal (or an int, or a string such as "66.67").
    """
    if isinstance(amount, float):
        raise TypeError("Use Decimal for money, not float")

    amount = Decimal(amount)  # accepts Decimal, int or numeric string

    # 3% of the amount, rounded to cents. ROUND_HALF_UP is the "school"
    # rule (0.005 -> 0.01). Python's built-in round() uses banker's
    # rounding (half to even), which is not what customers expect.
    fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)

    # Never charge less than the minimum fee.
    return max(fee, MINIMUM_FEE)
