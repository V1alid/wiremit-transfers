from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")  # was 0.3 (30%) in the original
MIN_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def calculate_fee(amount) -> Decimal:
    """3% of the amount, rounded half-up to the cent, never less than USD 2.00.

    Bugs fixed from the original:
      1. 0.3 is 30%, not 3%.
      2. `fee == 2` compares and throws the result away; the minimum was never applied.
      3. round(fee) rounds to whole dollars (and uses banker's rounding); money needs cents.
      4. Floats can't represent cents exactly; Decimal can.
    """
    # str() first so a float like 66.67 becomes Decimal("66.67"), not 66.670000000000001...
    fee = (Decimal(str(amount)) * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_FEE)
