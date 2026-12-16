"""NetCo adapter: Internet provider, no live inquiry.

NetCo has no live inquiry (docs/questions-and-decisions.md #12).
Payment is similar to ElectroCo (REST JSON, immediate confirmation).
"""
import logging
from decimal import Decimal
from typing import Any

from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    InquiryResult,
)

logger = logging.getLogger(__name__)


class NetCoAdapter:
    """NetCo adapter: REST JSON, no live inquiry.

    NetCo does not support bill inquiry - customers enter the amount.
    For Phase 2, this is a stub that can be expanded later.
    """

    def __init__(self, timeout: int = 10) -> None:
        self._timeout = timeout

    @property
    def biller_code(self) -> str:
        return "NETCO"

    def inquire(self, service_code: str, inputs: dict[str, Any]) -> InquiryResult:
        """NetCo does not support live inquiry."""
        return InquiryResult(
            success=True,
            bill_amount=None,  # No inquiry - customer enters amount
            details={"note": "NetCo does not support inquiry. Enter payment amount."},
            code="OK",
            reason="Enter the payment amount",
        )

    def pay(
        self, reference: str, service_code: str, inputs: dict[str, Any], amount: Decimal
    ) -> BillerResult:
        """Submit payment to NetCo.

        For Phase 2, this returns TIMEOUT to indicate the biller is not yet integrated.
        """
        logger.info(
            f"NetCo pay not yet implemented: ref={reference}, amount={amount}",
            extra={"biller_code": "NETCO", "reference": reference},
        )
        return BillerResult(
            status=BillerResultStatus.TIMEOUT,
            code="NOT_IMPLEMENTED",
            reason="NetCo integration is not yet available.",
        )

    def query(self, reference: str) -> BillerResult:
        """Query status - not implemented for NetCo stub."""
        return BillerResult(
            status=BillerResultStatus.TIMEOUT,
            code="NOT_IMPLEMENTED",
            reason="NetCo integration is not yet available.",
        )
