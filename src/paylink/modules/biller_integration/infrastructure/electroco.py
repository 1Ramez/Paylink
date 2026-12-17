"""ElectroCo integration. API v1 adapter here (REST JSON, pounds, confirmed at once); the
v2 adapter of the change request is in electroco_v2.py, chosen by ELECTROCO_API_VERSION."""
from decimal import Decimal

import httpx

from paylink.modules.biller_integration.application.gateway import (
    BillerIntegration,
    BillerProtocolError,
    BillerSettings,
)
from paylink.modules.biller_integration.domain.errors import BillNotFound
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry
from paylink.modules.biller_integration.infrastructure.electroco_v2 import ElectroCoV2Adapter
from paylink.modules.biller_integration.infrastructure.http import (
    NOT_RECEIVED_REASON,
    json_of,
    make_client,
    send,
)

BILLER = "ELECTROCO"


class ElectroCoAdapter:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        response = send(self.client, "POST", "/api/v1/bills/inquiry",
                        json={"meter_number": input_values["meter_number"]})
        data = json_of(response)
        if response.status_code == 404:
            raise BillNotFound(BILLER, data.get("error_code", "E404"),
                               data.get("message") or "ElectroCo has no bill for this meter.")
        if response.status_code != 200:
            raise BillerProtocolError(f"inquiry answered HTTP {response.status_code}")
        return BillInquiry(Decimal(data["amount_due"]), data.get("customer_name"),
                           {"period": str(data.get("period", ""))})

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        response = send(self.client, "POST", "/api/v1/payments", json={
            "reference": reference, "meter_number": input_values["meter_number"],
            "amount": f"{amount:.2f}",
        })
        return self._result(json_of(response))

    def query(self, reference: str) -> BillerResult:
        data = json_of(send(self.client, "GET", f"/api/v1/payments/{reference}"))
        if data.get("status") == "NOT_FOUND":
            return BillerResult.refused("NOT_FOUND_AT_BILLER", NOT_RECEIVED_REASON)
        return self._result(data)

    @staticmethod
    def _result(data: dict) -> BillerResult:
        if data.get("status") == "PAID":
            return BillerResult.paid(data.get("transaction_id"))
        if data.get("status") == "REJECTED":
            return BillerResult.refused(
                f"ELECTROCO_{data.get('error_code', 'REJECTED')}",
                data.get("message") or "ElectroCo refused the payment.",
            )
        raise BillerProtocolError(f"unexpected ElectroCo status {data.get('status')!r}")


class ElectroCoIntegration(BillerIntegration):
    biller_code = BILLER

    def create_gateway(self, settings: BillerSettings) -> "ElectroCoAdapter | ElectroCoV2Adapter":
        client = make_client(settings.base_url)
        if settings.options.get("api_version", "v1") == "v2":
            return ElectroCoV2Adapter(client, settings.options["secret"])
        return ElectroCoAdapter(client)
