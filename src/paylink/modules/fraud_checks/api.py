"""Public interface of Fraud Checks (M2). Payment Processing calls FraudService.check before
holding money. The rules form a Chain of Responsibility (application/handlers.py)."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable
from uuid import UUID


@dataclass(frozen=True)
class FraudRequest:
    payer_id: UUID
    bill_amount: Decimal
    service_min_amount: Decimal
    service_max_amount: Decimal


@dataclass(frozen=True)
class FraudDecision:
    allowed: bool
    code: str | None = None
    reason: str | None = None

    @classmethod
    def allow(cls) -> "FraudDecision":
        return cls(True)

    @classmethod
    def reject(cls, code: str, reason: str) -> "FraudDecision":
        return cls(False, code, reason)


@runtime_checkable
class FraudService(Protocol):
    def check(self, request: FraudRequest) -> FraudDecision: ...


class PaymentActivity(Protocol):
    """The payer's recent payments, provided by Payment Processing (it owns the payment table).

    Passed in by the caller so fraud_checks never imports payment_processing.
    """

    def total_today(self, payer_id: UUID, at: datetime) -> Decimal:
        """Sum of today's bill amounts that are not Rejected, Failed or Refunded."""
        ...

    def count_since(self, payer_id: UUID, since: datetime) -> int:
        """Payments the payer started at or after `since` (any state)."""
        ...


def fraud_service_for(session, activity: PaymentActivity) -> FraudService:
    """The real chain with M1's Accounts and rules in the caller's session."""
    from paylink.modules.accounts_wallet.api import accounts_for
    from paylink.modules.fees_commissions.api import default_rules_provider
    from paylink.modules.fraud_checks.application.chain import default_chain
    from paylink.shared.clock import SystemClock

    return default_chain(accounts_for(session), activity, default_rules_provider(),
                         SystemClock())
