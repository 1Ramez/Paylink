"""AquaCo adapter: SOAP-style XML, responses in 2-4 seconds.

Handles AquaCo error codes and maps them to clear customer messages.
See CLAUDE.md: reason = clear English customer message (becomes SMS text).
"""
import logging
import xml.etree.ElementTree as ET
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

# AquaCo error codes to customer-friendly messages
# See docs/questions-and-decisions.md #15
AQUACO_ERROR_MESSAGES = {
    "INVALID_ACCOUNT": "The water account number is not valid.",
    "ACCOUNT_CLOSED": "This water account has been closed.",
    "NO_BILL_DUE": "There is no bill due for this account.",
    "OVERPAYMENT": "The payment amount exceeds the bill amount.",
    "SYSTEM_ERROR": "AquaCo system is temporarily unavailable.",
    "DUPLICATE": "This payment has already been processed.",
}


def _get_error_message(code: str) -> str:
    """Get customer-friendly message for an AquaCo error code."""
    return AQUACO_ERROR_MESSAGES.get(
        code, f"Payment was refused by AquaCo (code: {code})"
    )


class AquaCoAdapter(BaseHttpAdapter):
    """AquaCo adapter: SOAP-style XML with 2-4 second responses.

    API endpoints (mock at AQUACO_URL):
    - GET /health
    - POST /soap/inquiry (XML) -> XML response
    - POST /soap/pay (XML) -> XML response
    - POST /soap/status (XML) -> XML response
    - POST /_control {mode, ms?, code?} (mock control, JSON)
    """

    def __init__(self, base_url: str, timeout: int = 10) -> None:
        super().__init__("AQUACO", base_url, timeout)

    @with_timeout_and_error_handling("inquiry")
    def inquire(self, service_code: str, inputs: dict[str, Any]) -> InquiryResult:
        account_number = inputs.get("account_number")
        xml_request = f"""<?xml version="1.0" encoding="UTF-8"?>
<Envelope>
  <Body>
    <InquiryRequest>
      <AccountNumber>{account_number}</AccountNumber>
    </InquiryRequest>
  </Body>
</Envelope>"""

        response = self.client.post(
            "/soap/inquiry",
            content=xml_request,
            headers={"Content-Type": "application/xml"},
        )
        response.raise_for_status()

        root = ET.fromstring(response.text)
        success = root.findtext(".//Success", "false").lower() == "true"

        if success:
            amount_str = root.findtext(".//Amount", "0")
            return InquiryResult(
                success=True,
                bill_amount=to_money(Decimal(amount_str)),
                details={"customer_name": root.findtext(".//CustomerName", "")},
                code="OK",
                reason="Inquiry successful",
            )
        else:
            code = root.findtext(".//ErrorCode", "UNKNOWN")
            return InquiryResult(
                success=False,
                bill_amount=None,
                details=None,
                code=code,
                reason=_get_error_message(code),
            )

    @with_timeout_and_error_handling("pay")
    def pay(
        self, reference: str, service_code: str, inputs: dict[str, Any], amount: Decimal
    ) -> BillerResult:
        """Submit payment to AquaCo.

        NEVER retry here - double-charge risk.
        """
        account_number = inputs.get("account_number")
        xml_request = f"""<?xml version="1.0" encoding="UTF-8"?>
<Envelope>
  <Body>
    <PaymentRequest>
      <Reference>{reference}</Reference>
      <AccountNumber>{account_number}</AccountNumber>
      <Amount>{to_money(amount)}</Amount>
    </PaymentRequest>
  </Body>
</Envelope>"""

        response = self.client.post(
            "/soap/pay",
            content=xml_request,
            headers={"Content-Type": "application/xml"},
        )
        response.raise_for_status()

        root = ET.fromstring(response.text)
        success = root.findtext(".//Success", "false").lower() == "true"

        if success:
            return BillerResult(
                status=BillerResultStatus.PAID,
                code="PAID",
                reason="Payment successful",
            )
        else:
            code = root.findtext(".//ErrorCode", "UNKNOWN")
            return BillerResult(
                status=BillerResultStatus.REFUSED,
                code=code,
                reason=_get_error_message(code),
            )

    @with_timeout_and_error_handling("query")
    def query(self, reference: str) -> BillerResult:
        """Query status of a previous payment."""
        xml_request = f"""<?xml version="1.0" encoding="UTF-8"?>
<Envelope>
  <Body>
    <StatusRequest>
      <Reference>{reference}</Reference>
    </StatusRequest>
  </Body>
</Envelope>"""

        response = self.client.post(
            "/soap/status",
            content=xml_request,
            headers={"Content-Type": "application/xml"},
        )
        response.raise_for_status()

        root = ET.fromstring(response.text)
        status_str = root.findtext(".//Status", "PENDING")

        status_map = {
            "PAID": BillerResultStatus.PAID,
            "REFUSED": BillerResultStatus.REFUSED,
            "NOT_FOUND": BillerResultStatus.REFUSED,
            "PENDING": BillerResultStatus.TIMEOUT,
        }
        status = status_map.get(status_str, BillerResultStatus.TIMEOUT)
        code = root.findtext(".//ErrorCode", status_str)

        return BillerResult(
            status=status,
            code=code,
            reason=_get_error_message(code) if status == BillerResultStatus.REFUSED else f"Status: {status_str}",
        )
