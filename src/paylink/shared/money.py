"""Money helper: every amount is a Decimal with 2 places, rounded ROUND_HALF_UP (decision 3)."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def to_money(value: Decimal | int | str) -> Decimal:
    """Return value as a Decimal quantized to 0.01 with ROUND_HALF_UP.

    Floats are refused because they cannot hold amounts like 1.005 exactly.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("money must be Decimal, int or str, never float or bool")
    try:
        amount = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"not a money amount: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError(f"not a money amount: {value!r}")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)
