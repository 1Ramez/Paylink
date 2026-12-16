"""TDD feature of Member 1: the fee calculator (brief section 2.6, US-08, FR-16).

Electricity and water 2.50; mobile 1.5% with a 1.00 minimum; internet 2.00 up to 200.00 and
4.00 above; 0.00 during a promotion for the chosen biller; agent commission 40% of the fee.
All money Decimal, ROUND_HALF_UP to 2 places.
"""
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from paylink.modules.fees_commissions.domain.fee_calculator import FeeCalculator, Promotion

AT = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
PROMO = Promotion(
    "ELECTROCO", datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 31, tzinfo=UTC)
)


@pytest.fixture
def calculator() -> FeeCalculator:
    return FeeCalculator()


def fee(calculator, category, amount, biller="ELECTROCO", at=AT, promotions=()):
    return calculator.calculate(category, biller, Decimal(amount), at, list(promotions))


@pytest.mark.parametrize(
    ("category", "amount", "expected"),
    [
        ("ELECTRICITY", "350.00", "2.50"),
        ("WATER", "100", "2.50"),
        ("MOBILE", "50", "1.00"),       # 0.75 is below the minimum
        ("MOBILE", "200", "3.00"),
        ("MOBILE", "66.67", "1.00"),
        ("MOBILE", "1000", "15.00"),
        ("MOBILE", "70.10", "1.05"),    # 1.0515 -> 1.05
        ("MOBILE", "70.30", "1.05"),    # 1.0545 -> 1.05
        ("MOBILE", "70.34", "1.06"),    # 1.0551 -> 1.06
        ("INTERNET", "200.00", "2.00"),
        ("INTERNET", "200.01", "4.00"),
        ("INTERNET", "15", "2.00"),
    ],
)
def test_fee_rules_of_section_2_6(calculator, category, amount, expected):
    assert fee(calculator, category, amount) == Decimal(expected)


def test_total_of_the_brief_example(calculator):
    amount = Decimal("350.00")
    assert amount + fee(calculator, "ELECTRICITY", "350.00") == Decimal("352.50")


def test_half_up_rounding_of_a_half_piaster(calculator):
    # 1.5% of 70.00 = 1.05 exactly; 1.5% of 103.00 = 1.545 -> 1.55 (HALF_UP, not banker's)
    assert fee(calculator, "MOBILE", "103.00") == Decimal("1.55")


def test_fee_is_always_two_decimal_places(calculator):
    assert fee(calculator, "WATER", "1").as_tuple().exponent == -2


def test_promotion_inside_the_window_makes_the_chosen_billers_fee_zero(calculator):
    assert fee(calculator, "ELECTRICITY", "350", "ELECTROCO", promotions=[PROMO]) == Decimal("0.00")


def test_promotion_does_not_touch_other_billers(calculator):
    assert fee(calculator, "WATER", "350", "AQUACO", promotions=[PROMO]) == Decimal("2.50")


def test_outside_the_window_the_fee_is_normal(calculator):
    after = datetime(2026, 12, 31, tzinfo=UTC)  # end is exclusive
    before = datetime(2026, 11, 30, 23, 59, tzinfo=UTC)
    for at in (after, before):
        assert fee(calculator, "ELECTRICITY", "350", at=at, promotions=[PROMO]) == Decimal("2.50")


def test_inactive_promotion_is_ignored(calculator):
    off = Promotion("ELECTROCO", PROMO.start_at, PROMO.end_at, active=False)
    assert fee(calculator, "ELECTRICITY", "350", promotions=[off]) == Decimal("2.50")


def test_unknown_category_is_refused(calculator):
    with pytest.raises(ValueError):
        fee(calculator, "GAS", "10")


@pytest.mark.parametrize(("fee_amount", "commission"), [("2.50", "1.00"), ("1.00", "0.40"),
                                                        ("1.55", "0.62"), ("0.00", "0.00")])
def test_agent_commission_is_40_percent_of_the_fee(calculator, fee_amount, commission):
    assert calculator.commission_for(Decimal(fee_amount), Decimal("0.40")) == Decimal(commission)
