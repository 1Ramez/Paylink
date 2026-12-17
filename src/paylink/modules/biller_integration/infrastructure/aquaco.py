"""AquaCo adapter: SOAP-style XML over HTTP with numeric result codes.

AquaCo's codes become AQUACO_<code> and a reason a customer can read (hard case 3: the SMS
must give a clear reason).
"""
import xml.etree.ElementTree as ET
from decimal import Decimal

import httpx

from paylink.modules.biller_integration.application.gateway import (
    BillerIntegration,
    BillerProtocolError,
    BillerSettings,
)
from paylink.modules.biller_integration.domain.errors import BillNotFound
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry
from paylink.modules.biller_integration.infrastructure.http import (
    NOT_RECEIVED_REASON,
    make_client,
    send,
)

BILLER = "AQUACO"
REASONS = {
    "10": "AquaCo does not know this water account number.",
    "31": "The amount is more than your AquaCo water bill.",
    "40": "Your AquaCo account is suspended. Please contact AquaCo.",
    "99": "AquaCo had a system error and did not take the payment.",
}


def _envelope(operation: str, **values: str) -> str:
    root = ET.Element("Envelope")
    node = ET.SubElement(ET.SubElement(root, "Body"), operation)
    for name, value in values.items():
        ET.SubElement(node, name).text = value
    return ET.tostring(root, encoding="unicode")


def _reason(code: str) -> str:
    return REASONS.get(code, f"AquaCo refused the payment (code {code}).")


class AquaCoAdapter:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def _call(self, operation: str, **values: str) -> dict[str, str]:
        response = send(self.client, "POST", "/soap", content=_envelope(operation, **values),
                        headers={"Content-Type": "text/xml; charset=utf-8"})
        try:
            node = ET.fromstring(response.text).find("Body")[0]
        except (ET.ParseError, TypeError, IndexError) as exc:
            raise BillerProtocolError(f"bad AquaCo XML (HTTP {response.status_code})") from exc
        return {child.tag: (child.text or "") for child in node}

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        data = self._call("GetBill", AccountNo=input_values["account_number"])
        code = data.get("ResultCode")
        if code != "0":
            raise BillNotFound(BILLER, f"AQUACO_{code}", _reason(code))
        return BillInquiry(Decimal(data["DueAmount"]), data.get("SubscriberName") or None)

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        data = self._call("PayBill", AccountNo=input_values["account_number"],
                          PaymentRef=reference, Amount=f"{amount:.2f}")
        code = data.get("ResultCode")
        if code == "0":
            return BillerResult.paid(data.get("ReceiptNo") or None)
        if not code:
            raise BillerProtocolError("AquaCo answer without ResultCode")
        return BillerResult.refused(f"AQUACO_{code}", _reason(code))

    def query(self, reference: str) -> BillerResult:
        data = self._call("GetPaymentStatus", PaymentRef=reference)
        status = data.get("Status")
        if status == "PAID":
            return BillerResult.paid(data.get("ReceiptNo") or None)
        if status == "FAILED":
            code = data.get("ResultCode", "99")
            return BillerResult.refused(f"AQUACO_{code}", _reason(code))
        if status == "UNKNOWN_REF":
            return BillerResult.refused("NOT_FOUND_AT_BILLER", NOT_RECEIVED_REASON)
        raise BillerProtocolError(f"unexpected AquaCo status {status!r}")


class AquaCoIntegration(BillerIntegration):
    biller_code = BILLER

    def create_gateway(self, settings: BillerSettings) -> AquaCoAdapter:
        return AquaCoAdapter(make_client(settings.base_url))
