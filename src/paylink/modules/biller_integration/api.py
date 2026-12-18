"""Public interface of Biller Integration (M3). Other modules import ONLY this file.

Used by Payment Processing (M2): inquire before paying, pay, and query an Unknown payment.
Every biller (ElectroCo REST JSON, AquaCo XML, TopUpNet async) answers with the same
BillerResult. The 10 s timeout is applied inside this module (TIMEOUT means Unknown).
Fake for tests: tests/fakes/billers.py.
"""
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol, runtime_checkable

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

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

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
    "callbacks_for_reference",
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


def callbacks_for_reference(session: "Session", reference: str) -> list[dict[str, object]]:
    """Biller callbacks recorded for a payment reference (support history, FR-20)."""
    from sqlalchemy import select

    from paylink.modules.biller_integration.infrastructure.models import BillerCallbackRow

    rows = session.execute(
        select(BillerCallbackRow)
        .where(BillerCallbackRow.reference == reference)
        .order_by(BillerCallbackRow.received_at)
    ).scalars()
    return [
        {
            "biller_code": row.biller_code,
            "outcome": row.outcome,
            "code": row.code,
            "reason": row.reason,
            "biller_reference": row.biller_reference,
            "received_at": row.received_at,
            "duplicate_count": row.duplicate_count,
        }
        for row in rows
    ]
