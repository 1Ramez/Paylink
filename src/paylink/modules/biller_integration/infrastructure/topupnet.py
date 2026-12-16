"""TopUpNet adapter: REST JSON, asynchronous. pay() only gets ACCEPTED; the final result comes
to POST /callbacks/topupnet (see the callback handling) or through query()."""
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
    json_of,
    make_client,
    send,
)

BILLER = "TOPUPNET"
FAILED_REASON = "TopUpNet could not complete the top-up."


class TopUpNetAdapter:
    def __init__(self, client: httpx.Client, callback_url: str) -> None:
        self.client = client
        self.callback_url = callback_url

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        phone = input_values["phone_number"]
        data = json_of(send(self.client, "GET", f"/v1/msisdn/{phone}"))
        if not data.get("active"):
            raise BillNotFound(BILLER, "TN404", "This mobile number is not active.")
        return BillInquiry(None, None, {"operator": str(data.get("operator", ""))})

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        response = send(self.client, "POST", "/v1/topups", json={
            "reference": reference, "msisdn": input_values["phone_number"],
            "amount": f"{amount:.2f}", "callback_url": self.callback_url,
        })
        data = json_of(response)
        if response.status_code == 202 and data.get("status") == "ACCEPTED":
            return BillerResult.accepted(data.get("transaction_id"))
        raise BillerProtocolError(f"TopUpNet answered HTTP {response.status_code}")

    def query(self, reference: str) -> BillerResult:
        response = send(self.client, "GET", f"/v1/topups/{reference}")
        data = json_of(response)
        status = data.get("status")
        if response.status_code == 404 or status == "NOT_FOUND":
            return BillerResult.refused("NOT_FOUND_AT_BILLER", NOT_RECEIVED_REASON)
        if status == "SUCCESS":
            return BillerResult.paid(data.get("transaction_id"))
        if status == "FAILED":
            return BillerResult.refused("TOPUPNET_FAILED", FAILED_REASON,
                                        data.get("transaction_id"))
        if status == "PENDING":
            return BillerResult.accepted(data.get("transaction_id"))
        raise BillerProtocolError(f"unexpected TopUpNet status {status!r}")


class TopUpNetIntegration(BillerIntegration):
    biller_code = BILLER

    def create_gateway(self, settings: BillerSettings) -> TopUpNetAdapter:
        return TopUpNetAdapter(make_client(settings.base_url), settings.options["callback_url"])
