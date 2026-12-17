"""FeesService: the Fees interface of api.py over the versioned fee rules and promotions."""
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from paylink.modules.fees_commissions.api import FeeQuote, FeeRuleNotFound, RulesProvider
from paylink.modules.fees_commissions.domain.fee_calculator import (
    FeeCalculator,
    FeeRule,
    Promotion,
    active_promotion,
)
from paylink.shared.money import to_money


class FeeRepository(Protocol):
    def rule_for(self, service_id: UUID, at: datetime) -> FeeRule | None: ...

    def promotions_for(self, biller_code: str, at: datetime) -> list[Promotion]: ...


class FeesService:
    def __init__(self, repository: FeeRepository, rules: RulesProvider) -> None:
        self.repository = repository
        self.rules = rules

    def quote(self, service_id: UUID, biller_code: str, category: str, amount: Decimal,
              at: datetime) -> FeeQuote:
        """category is not needed: the service's own rule decides (kept for the contract)."""
        amount = to_money(amount)
        rule = self.repository.rule_for(service_id, at)
        if rule is None:
            raise FeeRuleNotFound(service_id)
        promotions = self.repository.promotions_for(biller_code, at)
        fee = FeeCalculator.calculate_with(rule, biller_code, amount, at, promotions)
        promotion = active_promotion(promotions, biller_code, at)
        return FeeQuote(fee, amount + fee, rule.id, rule.version,
                        promotion.id if promotion else None)

    def commission_for(self, fee: Decimal) -> Decimal:
        return FeeCalculator.commission_for(to_money(fee), self.rules.current().commission_rate)
