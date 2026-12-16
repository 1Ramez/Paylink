"""ElectroCo adapter: REST JSON, immediate confirmation.

ElectroCo v2 uses piasters (int) internally. We convert Decimal <-> int here.
See CLAUDE.md: ElectroCo v2 piasters: int <-> Decimal only in biller_integration.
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


def _egp_to_piasters(amount: Decimal) -> int:
    """Convert EGP Decimal to piasters int (100 piasters = 1 EGP)."""
    return int(to_money(amount) * 100)


def _piasters_to_egp(piasters: int) -> Decimal:
    """Convert piasters int to EGP Decimal."""
    return to_money(Decimal(piasters) / 100)


class ElectroCoAdapter(BaseHttpAdapter):
    """ElectroCo adapter: REST JSON with immediate confirmation.

    API endpoints (mock at ELECTROCO_URL):
    - GET /health
    - POST /inquiry {meter_number} -> {success, amount_piasters, ...}
    - POST /pay {reference, meter_number, amount_piasters} -> {success, code, message}
    - GET /status/{reference} -> {status, code, message}
    - POST /_control {mode, ms?, code?} (mock control)
    """

    def __init__(self, base_url: str, timeout: int = 10) -> None:
        super().__init__("ELECTROCO", base_url, timeout)

    @with_timeout_and_error_handling("inquiry")
    def inquire(self, service_code: str, inputs: dict[str, Any]) -> InquiryResult:
        meter_number = inputs.get("meter_number")
        response = self.client.post("/inquiry", json={"meter_number": meter_number})
        response.raise_for_status()
        data = response.json()

        if data.get("success"):
            return InquiryResult(
                success=True,
                bill_amount=_piasters_to_egp(data["amount_piasters"]),
                details={"customer_name": data.get("customer_name")},
                code="OK",
                reason="Inquiry successful",
            )
        else:
            return InquiryResult(
                success=False,
                bill_amount=None,
                details=None,
                code=data.get("code", "INQUIRY_FAILED"),
                reason=data.get("message", "Inquiry failed"),
            )

    @with_timeout_and_error_handling("pay")
    def pay(
        self, reference: str, service_code: str, inputs: dict[str, Any], amount: Decimal
    ) -> BillerResult:
        """Submit payment to ElectroCo.

        NEVER retry here - M2 (payment_processing) handles re-queries.
        """
        meter_number = inputs.get("meter_number")
        response = self.client.post(
            "/pay",
            json={
                "reference": reference,
                "meter_number": meter_number,
                "amount_piasters": _egp_to_piasters(amount),
            },
        )
        response.raise_for_status()
        data = response.json()

        if data.get("success"):
            return BillerResult(
                status=BillerResultStatus.PAID,
                code="PAID",
                reason="Payment successful",
            )
        else:
            return BillerResult(
                status=BillerResultStatus.REFUSED,
                code=data.get("code", "PAYMENT_REFUSED"),
                reason=data.get("message", "Payment was refused by ElectroCo"),
            )

    @with_timeout_and_error_handling("query")
    def query(self, reference: str) -> BillerResult:
        """Query status of a previous payment."""
        response = self.client.get(f"/status/{reference}")
        response.raise_for_status()
        data = response.json()

        status_map = {
            "PAID": BillerResultStatus.PAID,
            "REFUSED": BillerResultStatus.REFUSED,
            "NOT_FOUND": BillerResultStatus.REFUSED,
            "PENDING": BillerResultStatus.TIMEOUT,
        }

        status_str = data.get("status", "PENDING")
        status = status_map.get(status_str, BillerResultStatus.TIMEOUT)

        return BillerResult(
            status=status,
            code=data.get("code", status_str),
            reason=data.get("message", f"Status: {status_str}"),
        )
