"""Ports (interfaces) for biller integration.

BillerAdapter is the common interface for all biller integrations.
Adapters translate between the common format and each biller's protocol.
"""
from decimal import Decimal
from typing import Any, Protocol

from paylink.modules.biller_integration.domain.result import BillerResult, InquiryResult


class BillerAdapter(Protocol):
    """Common interface for all biller integrations (Adapter pattern).

    Each biller has its own adapter that implements this interface.
    The adapter handles protocol translation, timeout, and error mapping.

    - 10s timeout lives inside adapters
    - ConnectError -> REFUSED BILLER_UNAVAILABLE
    - Timeout, 5xx, bad response -> TIMEOUT (payment goes Unknown)
    """

    @property
    def biller_code(self) -> str:
        """The biller code this adapter handles."""
        ...

    def inquire(
        self, service_code: str, inputs: dict[str, Any]
    ) -> InquiryResult:
        """Query the bill amount.

        Returns InquiryResult with success=True and bill_amount if successful.
        Returns InquiryResult with success=False and code/reason on failure.
        """
        ...

    def pay(
        self, reference: str, service_code: str, inputs: dict[str, Any], amount: Decimal
    ) -> BillerResult:
        """Submit a payment to the biller.

        reference: PayLink payment reference (for idempotency)
        service_code: the service within this biller
        inputs: validated input values (meter_number, phone_number, etc.)
        amount: BILL amount (fee excluded)

        Returns:
        - PAID: biller confirmed success
        - REFUSED: biller explicitly refused (e.g., invalid meter, overpayment)
        - ACCEPTED: biller accepted but result pending (TopUpNet)
        - TIMEOUT: no response within 10s, or server error

        NEVER retry pay() inside an adapter (double-charge risk).
        """
        ...

    def query(self, reference: str) -> BillerResult:
        """Query the status of a previous payment.

        Used for re-queries of Unknown payments (FR-13).
        """
        ...
