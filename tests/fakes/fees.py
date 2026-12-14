"""Fake Fees with the real section 2.6 numbers, for the payment and inquiry tests."""
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from paylink.modules.fees_commissions.api import BusinessRules, FeeQuote
from paylink.shared.money import to_money

FAKE_RULE_IDS = {
    "ELECTRICITY": UUID("00000000-0000-0000-0000-0000000fee01"),
    "WATER": UUID("00000000-0000-0000-0000-0000000fee02"),
    "MOBILE": UUID("00000000-0000-0000-0000-0000000fee03"),
    "INTERNET": UUID("00000000-0000-0000-0000-0000000fee04"),
}
FAKE_PROMOTION_ID = UUID("00000000-0000-0000-0000-00000000f0f0")


class FakeFees:
    """promotion=(biller_code, start, end) gives a 0.00 fee for that biller in [start, end)."""

    def __init__(
        self,
        promotion: tuple[str, datetime, datetime] | None = None,
        rules: BusinessRules | None = None,
    ) -> None:
        self.promotion = promotion
        self.rules = rules or BusinessRules()

    def quote(
        self, service_id: UUID, biller_code: str, category: str, amount: Decimal, at: datetime
    ) -> FeeQuote:
        amount = to_money(amount)
        promotion_id = None
        if self.promotion and self.promotion[0] == biller_code:
            _, start, end = self.promotion
            if start <= at < end:
                promotion_id = FAKE_PROMOTION_ID
        fee = Decimal("0.00") if promotion_id else self._fee(category, amount)
        return FeeQuote(fee, amount + fee, FAKE_RULE_IDS[category], 1, promotion_id)

    def commission_for(self, fee: Decimal) -> Decimal:
        return (to_money(fee) * self.rules.commission_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @staticmethod
    def _fee(category: str, amount: Decimal) -> Decimal:
        if category in ("ELECTRICITY", "WATER"):
            return Decimal("2.50")
        if category == "MOBILE":
            return max(to_money(amount * Decimal("0.015")), Decimal("1.00"))
        if category == "INTERNET":
            return Decimal("2.00") if amount <= Decimal("200.00") else Decimal("4.00")
        raise ValueError(f"unknown category {category}")
