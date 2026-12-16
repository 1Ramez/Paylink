"""TopUpNet adapter: REST JSON, returns ACCEPTED and sends callback.

TopUpNet is asynchronous: pay() returns ACCEPTED immediately,
the final result comes via POST /callbacks/topupnet.

Duplicate callback handling (US-19, hard case #6):
- First valid callback wins
- Duplicate is ignored and logged
- Conflicting result is ignored, logged, and flagged for support
"""
import logging
from decimal import Decimal
from typing import Any

from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    InquiryResult,
)
from paylink.modules.biller_integration.infrastructure.base_adapter import (
    BaseHttpAdapter,
    with_timeout_and_error_handling,
)
from paylink.shared.money import to_money

logger = logging.getLogger(__name__)


class TopUpNetAdapter(BaseHttpAdapter):
    """TopUpNet adapter: REST JSON with async callback.

    API endpoints (mock at TOPUPNET_URL):
    - GET /health
    - POST /topup {reference, phone_number, amount, callback_url}
      -> {accepted: true, transaction_id} (immediate)
      -> Callback to callback_url with final result
    - GET /status/{reference} -> {status, code, message}
    - POST /_control {mode, ms?, code?} (mock control)

    For TopUpNet, customers enter the top-up amount directly (no inquiry needed).
    """

    def __init__(
        self, base_url: str, timeout: int = 10, callback_url: str = ""
    ) -> None:
        super().__init__("TOPUPNET", base_url, timeout)
        self._callback_url = callback_url

    @with_timeout_and_error_handling("inquiry")
    def inquire(self, service_code: str, inputs: dict[str, Any]) -> InquiryResult:
        """TopUpNet does not support bill inquiry.

        For mobile top-ups, the customer specifies the amount directly.
        Return success with amount=0 to indicate no bill to pay.
        """
        return InquiryResult(
            success=True,
            bill_amount=None,  # No bill - customer chooses amount
            details={"note": "TopUpNet does not support inquiry. Enter top-up amount."},
            code="OK",
            reason="Enter the top-up amount",
        )

    @with_timeout_and_error_handling("pay")
    def pay(
        self, reference: str, service_code: str, inputs: dict[str, Any], amount: Decimal
    ) -> BillerResult:
        """Submit top-up to TopUpNet.

        Returns ACCEPTED immediately. Final result comes via callback.
        NEVER retry here - double-charge risk.
        """
        phone_number = inputs.get("phone_number")
        response = self.client.post(
            "/topup",
            json={
                "reference": reference,
                "phone_number": phone_number,
                "amount": str(to_money(amount)),
                "callback_url": self._callback_url,
            },
        )
        response.raise_for_status()
        data = response.json()

        if data.get("accepted"):
            return BillerResult(
                status=BillerResultStatus.ACCEPTED,
                code="ACCEPTED",
                reason="Top-up request accepted. Processing...",
            )
        else:
            # Immediate rejection (e.g., invalid phone number)
            return BillerResult(
                status=BillerResultStatus.REFUSED,
                code=data.get("code", "REJECTED"),
                reason=data.get("message", "Top-up request was rejected"),
            )

    @with_timeout_and_error_handling("query")
    def query(self, reference: str) -> BillerResult:
        """Query status of a previous top-up."""
        response = self.client.get(f"/status/{reference}")
        response.raise_for_status()
        data = response.json()

        status_map = {
            "PAID": BillerResultStatus.PAID,
            "SUCCESS": BillerResultStatus.PAID,
            "REFUSED": BillerResultStatus.REFUSED,
            "FAILED": BillerResultStatus.REFUSED,
            "NOT_FOUND": BillerResultStatus.REFUSED,
            "PENDING": BillerResultStatus.ACCEPTED,
            "ACCEPTED": BillerResultStatus.ACCEPTED,
        }

        status_str = data.get("status", "PENDING")
        status = status_map.get(status_str, BillerResultStatus.TIMEOUT)

        return BillerResult(
            status=status,
            code=data.get("code", status_str),
            reason=data.get("message", f"Status: {status_str}"),
        )
