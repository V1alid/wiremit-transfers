from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected",
    [
        # The five cases from the brief
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),   # 2.0001 rounds to 2.00
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
        # Edge cases
        ("66.66", "2.00"),   # 1.9998 is below the minimum
        ("75.50", "2.27"),   # 2.265 rounds half-up, not to even
        ("123.45", "3.70"),  # 3.7035
    ],
)
def test_fee(amount, expected):
    fee = calculate_fee(Decimal(amount))
    assert fee == Decimal(expected)
    assert fee.as_tuple().exponent == -2  # always exactly two decimal places


def test_accepts_float_without_float_errors():
    assert calculate_fee(66.67) == Decimal("2.00")
    assert calculate_fee(100) == Decimal("3.00")
