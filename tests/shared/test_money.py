from decimal import Decimal

import pytest

from paylink.shared.money import to_money


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("1.005"), Decimal("1.01")),
        ("1.005", Decimal("1.01")),
        ("352.5", Decimal("352.50")),
        (Decimal("0.004"), Decimal("0.00")),
        (10, Decimal("10.00")),
        (Decimal("-1.005"), Decimal("-1.01")),
    ],
)
def test_to_money_quantizes_to_two_places_half_up(value, expected):
    result = to_money(value)

    assert result == expected
    assert result.as_tuple().exponent == -2


def test_to_money_rejects_float():
    with pytest.raises(TypeError):
        to_money(1.005)


def test_to_money_rejects_bool():
    with pytest.raises(TypeError):
        to_money(True)


def test_to_money_rejects_text_that_is_not_a_number():
    with pytest.raises(ValueError):
        to_money("ten")
