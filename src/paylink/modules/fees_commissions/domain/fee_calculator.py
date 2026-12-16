"""Fee calculator (brief section 2.6). Simplest version that passes the tests."""
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Promotion:
    biller_code: str
    start_at: datetime
    end_at: datetime
    active: bool = True


class FeeCalculator:
    def calculate(self, category, biller_code, amount, at, promotions):
        for promotion in promotions:
            if (promotion.active and promotion.biller_code == biller_code
                    and promotion.start_at <= at < promotion.end_at):
                return Decimal("0.00")
        if category == "ELECTRICITY" or category == "WATER":
            return Decimal("2.50")
        elif category == "MOBILE":
            fee = (amount * Decimal("0.015")).quantize(CENT, rounding=ROUND_HALF_UP)
            if fee < Decimal("1.00"):
                fee = Decimal("1.00")
            return fee
        elif category == "INTERNET":
            if amount <= Decimal("200.00"):
                return Decimal("2.00")
            else:
                return Decimal("4.00")
        else:
            raise ValueError("unknown category " + category)

    def commission_for(self, fee, rate):
        return (fee * rate).quantize(CENT, rounding=ROUND_HALF_UP)
