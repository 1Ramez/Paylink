"""Public interface of Fees & Commissions (M1). Other modules import ONLY this file.

Used by Payment Processing (M2) and Biller Catalog inquiry (M3).
Fakes for tests: tests/fakes/fees.py and tests/fakes/rules.py.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

from paylink.shared.errors import DomainError

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


@dataclass(frozen=True)
class FeeQuote:
    """Fee for one payment. total = amount + fee. rule_id/rule_version go on the payment row."""

    fee: Decimal
    total: Decimal
    rule_id: UUID
    rule_version: int
    promotion_id: UUID | None


class FeeRuleNotFound(DomainError):
    """The service has no fee rule in force: an admin must add one before it can be paid."""

    def __init__(self, service_id: UUID) -> None:
        super().__init__("FEE_RULE_NOT_FOUND", "This service has no fee rule yet.", 409,
                         {"service_id": str(service_id)})


@runtime_checkable
class Fees(Protocol):
    def quote(
        self, service_id: UUID, biller_code: str, category: str, amount: Decimal, at: datetime
    ) -> FeeQuote:
        """Fee for `amount` on a service at time `at` (section 2.6, promotions included).

        [Guess] biller_code and category are passed in so Fees never calls the Catalog (M3).
        category is ELECTRICITY, WATER, MOBILE or INTERNET.
        """
        ...

    def commission_for(self, fee: Decimal) -> Decimal:
        """Agent commission for a fee: commission_rate (40%) of the fee, ROUND_HALF_UP."""
        ...


def _money(value: str) -> Decimal:
    return Decimal(value)


@dataclass(frozen=True)
class BusinessRules:
    """Every number of section 2.6 (and the technical timings) in one place.

    Read at run time through RulesProvider.current(); never copy these numbers into code.
    """

    daily_limit_basic: Decimal = field(default_factory=lambda: _money("5000.00"))
    daily_limit_verified: Decimal = field(default_factory=lambda: _money("30000.00"))
    min_payment: Decimal = field(default_factory=lambda: _money("5.00"))
    max_payment: Decimal = field(default_factory=lambda: _money("10000.00"))
    commission_rate: Decimal = field(default_factory=lambda: Decimal("0.40"))
    velocity_max_payments: int = 5
    velocity_window_seconds: int = 60
    velocity_block_minutes: int = 10
    biller_timeout_seconds: int = 10
    requery_delays_minutes: tuple[int, ...] = (1, 5, 15)
    notification_retries: int = 3


@runtime_checkable
class RulesProvider(Protocol):
    def current(self) -> BusinessRules:
        """The rules in force now (editable by admins without a redeploy, FR-24)."""
        ...


def default_rules_provider() -> RulesProvider:
    """Provider to use until the database-backed one exists (returns the section 2.6 values)."""
    from paylink.modules.fees_commissions.application.rules import StaticRulesProvider

    return StaticRulesProvider()


def rules_for(session: "Session") -> RulesProvider:
    """The rules in the app_setting table (FR-24), read at each current() in the caller's session.
    Use it wherever a session exists; default_rules_provider() stays for code with none."""
    from paylink.modules.fees_commissions.infrastructure.settings import SessionRulesProvider

    return SessionRulesProvider(session)


def fees_for(session: "Session") -> Fees:
    """The real Fees (versioned fee_rule rows and promotions), reading in the caller's session."""
    from paylink.modules.fees_commissions.application.fees import FeesService
    from paylink.modules.fees_commissions.infrastructure.repository import SqlFeeRepository

    return FeesService(SqlFeeRepository(session), rules_for(session))
