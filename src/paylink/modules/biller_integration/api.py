"""Public interface of Biller Integration (M3). Other modules import ONLY this file.

Used by Payment Processing (M2): inquire before paying, pay, and query an Unknown payment.
Every biller (ElectroCo REST JSON, AquaCo XML, TopUpNet async) answers with the same
BillerResult. The 10 s timeout is applied inside this module (TIMEOUT means Unknown).
Fake for tests: tests/fakes/billers.py.
"""
from decimal import Decimal
from typing import Protocol, runtime_checkable

from paylink.modules.biller_catalog.api import ServiceInfo
from paylink.modules.biller_integration.domain.errors import (
    BillerTimeout,
    BillerUnavailable,
    BillNotFound,
    InvalidCallback,
    UnsupportedBiller,
)
from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    BillInquiry,
)

__all__ = [
    "BillInquiry",
    "BillNotFound",
    "BillerResult",
    "BillerResultStatus",
    "BillerTimeout",
    "BillerUnavailable",
    "Billers",
    "InvalidCallback",
    "UnsupportedBiller",
    "default_billers",
]


@runtime_checkable
class Billers(Protocol):
    def inquire(self, service: ServiceInfo, input_values: dict[str, str]) -> BillInquiry:
        """Ask the biller what is owed. Raise BillNotFound (404), BillerUnavailable (503),
        BillerTimeout (504) or UnsupportedBiller (404)."""
        ...

    def pay(
        self, reference: str, service: ServiceInfo, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        """Send the payment with PayLink's unique reference. Never raises for biller problems:
        PAID, REFUSED (code + reason; also when the biller could not be reached at all),
        ACCEPTED (TopUpNet: final result comes by callback) or TIMEOUT (Unknown).
        Raise UnsupportedBiller only for a biller with no integration."""
        ...

    def query(self, reference: str, biller_code: str) -> BillerResult:
        """Ask the biller again about a payment (re-queries of Unknown payments)."""
        ...


def default_billers() -> Billers:
    """The real Billers with the configured integrations (process-wide, gateways are reused)."""
    from paylink.modules.biller_integration.infrastructure.wiring import default_biller_service

    return default_biller_service()
