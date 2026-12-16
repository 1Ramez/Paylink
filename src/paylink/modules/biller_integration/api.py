"""Public interface of Biller Integration (M3). Other modules import ONLY this file.

Used by Payment Processing (M2) for inquire, pay, query operations.
Fakes for tests: tests/fakes/biller_gateway.py.

Contracts provided:
- Billers.inquire(service_id, inputs) -> InquiryResult
- Billers.pay(ref, service, inputs, amount) -> BillerResult(PAID|REFUSED|ACCEPTED|TIMEOUT)
- Billers.query(ref) -> BillerResult
- Billers.handle_callback(...) for TopUpNet callbacks

Rules:
- 10s timeout lives inside adapters
- ConnectError -> REFUSED BILLER_UNAVAILABLE
- Timeout, 5xx, bad response -> TIMEOUT (payment goes Unknown)
- reason = clear English customer message (becomes SMS text)
- amount = BILL amount (fee excluded)
- NEVER retry pay() inside an adapter (double-charge risk)
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    InquiryResult,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

# Re-export result types
__all__ = [
    "BillerResult",
    "BillerResultStatus",
    "InquiryResult",
    "Billers",
    "billers_for",
    "CallbackResult",
]


@dataclass(frozen=True)
class CallbackResult:
    """Result of processing a callback.

    applied: True if the callback was processed successfully
    duplicate: True if this was a duplicate callback (ignored)
    reference: the payment reference from the callback
    status: the BillerResultStatus if applied
    """

    applied: bool
    duplicate: bool
    reference: str
    status: BillerResultStatus | None = None
    message: str = ""


@runtime_checkable
class Billers(Protocol):
    """Interface for biller operations.

    Uses the Adapter Factory pattern internally to route to the right biller.
    """

    def inquire(
        self, service_id: UUID, biller_code: str, inputs: dict[str, Any]
    ) -> InquiryResult:
        """Query the bill amount from a biller.

        service_id: the service to query
        biller_code: ELECTROCO, AQUACO, TOPUPNET, NETCO
        inputs: validated input values (meter_number, phone_number, etc.)

        Returns InquiryResult with success=True and bill_amount if successful.
        """
        ...

    def pay(
        self,
        reference: str,
        service_id: UUID,
        biller_code: str,
        inputs: dict[str, Any],
        amount: Decimal,
    ) -> BillerResult:
        """Submit a payment to a biller.

        reference: PayLink payment reference (for idempotency)
        service_id: the service being paid
        biller_code: ELECTROCO, AQUACO, TOPUPNET, NETCO
        inputs: validated input values
        amount: BILL amount (fee excluded)

        Returns:
        - PAID: biller confirmed success
        - REFUSED: biller explicitly refused
        - ACCEPTED: biller accepted but result pending (TopUpNet)
        - TIMEOUT: no response within 10s, or server error

        NEVER retry here - M2 handles re-queries.
        """
        ...

    def query(self, reference: str, biller_code: str) -> BillerResult:
        """Query the status of a previous payment.

        Used for re-queries of Unknown payments (FR-13).
        """
        ...

    def handle_callback(
        self, biller_code: str, payload: dict[str, Any]
    ) -> CallbackResult:
        """Process a callback from an async biller (TopUpNet).

        Returns CallbackResult indicating if the callback was applied.
        Duplicate callbacks are ignored and logged.
        """
        ...


class BillersService:
    """Implementation of the Billers protocol using the AdapterFactory."""

    def __init__(self) -> None:
        from paylink.modules.biller_integration.application.adapter_factory import (
            AdapterFactory,
        )

        self._factory = AdapterFactory()
        self._processed_callbacks: set[str] = set()  # In-memory for now

    def inquire(
        self, service_id: UUID, biller_code: str, inputs: dict[str, Any]
    ) -> InquiryResult:
        adapter = self._factory.get_adapter(biller_code)
        # service_code is derived from service_id in real impl
        return adapter.inquire("", inputs)

    def pay(
        self,
        reference: str,
        service_id: UUID,
        biller_code: str,
        inputs: dict[str, Any],
        amount: Decimal,
    ) -> BillerResult:
        adapter = self._factory.get_adapter(biller_code)
        return adapter.pay(reference, "", inputs, amount)

    def query(self, reference: str, biller_code: str) -> BillerResult:
        adapter = self._factory.get_adapter(biller_code)
        return adapter.query(reference)

    def handle_callback(
        self, biller_code: str, payload: dict[str, Any]
    ) -> CallbackResult:
        """Process TopUpNet callback.

        First valid callback wins. Duplicates are ignored and logged.
        """
        import logging

        logger = logging.getLogger(__name__)

        reference = payload.get("reference", "")
        callback_id = f"{biller_code}:{reference}"

        # Check for duplicate
        if callback_id in self._processed_callbacks:
            logger.info(
                f"Duplicate callback ignored: {callback_id}",
                extra={"biller_code": biller_code, "reference": reference},
            )
            return CallbackResult(
                applied=False,
                duplicate=True,
                reference=reference,
                message="Duplicate callback ignored",
            )

        # Process the callback
        status_str = payload.get("status", "").upper()
        status_map = {
            "SUCCESS": BillerResultStatus.PAID,
            "PAID": BillerResultStatus.PAID,
            "FAILED": BillerResultStatus.REFUSED,
            "REFUSED": BillerResultStatus.REFUSED,
        }
        status = status_map.get(status_str)

        if not status:
            logger.warning(
                f"Unknown callback status: {status_str}",
                extra={"biller_code": biller_code, "reference": reference},
            )
            return CallbackResult(
                applied=False,
                duplicate=False,
                reference=reference,
                message=f"Unknown status: {status_str}",
            )

        # Mark as processed
        self._processed_callbacks.add(callback_id)

        logger.info(
            f"Callback processed: {callback_id} -> {status}",
            extra={"biller_code": biller_code, "reference": reference, "status": status},
        )

        return CallbackResult(
            applied=True,
            duplicate=False,
            reference=reference,
            status=status,
            message=payload.get("message", ""),
        )


# Singleton instance
_billers_instance: BillersService | None = None


def billers_for(session: "Session | None" = None) -> Billers:
    """Get the Billers implementation.

    Session is not currently used but included for consistency with other modules.
    """
    global _billers_instance
    if _billers_instance is None:
        _billers_instance = BillersService()
    return _billers_instance
