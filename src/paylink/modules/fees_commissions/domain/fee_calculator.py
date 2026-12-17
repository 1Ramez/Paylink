"""FeeCalculator: applies a promotion first (fee 0 for the chosen biller inside [start, end)),
otherwise the fee rule's strategy. The rules are data (strategy_type + parameters), so a rule
can change while the program runs (FR-24)."""
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from paylink.modules.fees_commissions.domain.strategies import FeeStrategy, money, strategy_for


@dataclass(frozen=True)
class Promotion:
    biller_code: str
    start_at: datetime
    end_at: datetime
    active: bool = True
    id: UUID | None = None

    def applies_to(self, biller_code: str, at: datetime) -> bool:
        return self.active and self.biller_code == biller_code and self.start_at <= at < self.end_at


@dataclass(frozen=True)
class FeeRule:
    """One immutable version of a service's fee rule."""

    strategy_type: str
    parameters: Mapping[str, Any]
    id: UUID | None = None
    version: int = 1
    service_id: UUID | None = None
    strategy: FeeStrategy = field(init=False, compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "strategy", strategy_for(self.strategy_type, self.parameters))


# Section 2.6 as data, per category (the database rules per service use the same shapes).
SECTION_2_6 = {
    "ELECTRICITY": FeeRule("FIXED", {"amount": "2.50"}),
    "WATER": FeeRule("FIXED", {"amount": "2.50"}),
    "MOBILE": FeeRule("PERCENTAGE", {"rate": "0.015", "minimum": "1.00"}),
    "INTERNET": FeeRule("TIERED", {"tiers": [{"up_to": "200.00", "fee": "2.00"}],
                                   "above_fee": "4.00"}),
}


def active_promotion(
    promotions: Iterable[Promotion], biller_code: str, at: datetime
) -> Promotion | None:
    return next((p for p in promotions if p.applies_to(biller_code, at)), None)


class FeeCalculator:
    def __init__(self, rules_by_category: Mapping[str, FeeRule] | None = None) -> None:
        self.rules_by_category = dict(rules_by_category or SECTION_2_6)

    def calculate(self, category: str, biller_code: str, amount: Decimal, at: datetime,
                  promotions: Iterable[Promotion]) -> Decimal:
        rule = self.rules_by_category.get(category)
        if rule is None:
            raise ValueError(f"unknown category {category!r}")
        return self.calculate_with(rule, biller_code, amount, at, promotions)

    @staticmethod
    def calculate_with(rule: FeeRule, biller_code: str, amount: Decimal, at: datetime,
                       promotions: Iterable[Promotion]) -> Decimal:
        if active_promotion(promotions, biller_code, at):
            return Decimal("0.00")
        return rule.strategy.calculate(amount)

    @staticmethod
    def commission_for(fee: Decimal, rate: Decimal) -> Decimal:
        return money(fee * rate)
