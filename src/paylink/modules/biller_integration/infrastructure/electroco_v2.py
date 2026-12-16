"""ElectroCo API v2 adapter (Phase 2 change request).

What changed at ElectroCo: new field names (meterNo, paymentRef, ...), amounts in piasters
(integers, 100 piasters = 1 EGP) and every request signed with
X-Signature = hex HMAC-SHA256(secret, timestamp + "." + body). The conversion stays inside
this file: the rest of PayLink keeps Decimal pounds and the same BillerResult.
"""
import hashlib
import hmac
import json
import time
from decimal import Decimal

import httpx

from paylink.modules.biller_integration.application.gateway import BillerProtocolError
from paylink.modules.biller_integration.domain.errors import BillNotFound
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry
from paylink.modules.biller_integration.infrastructure.http import (
    NOT_RECEIVED_REASON,
    json_of,
    send,
)

BILLER = "ELECTROCO"


def piasters(amount: Decimal) -> int:
    value = amount * 100
    if value != value.to_integral_value():
        raise ValueError(f"{amount} has more than 2 decimal places")
    return int(value)


def pounds(amount_piasters: int) -> Decimal:
    return (Decimal(int(amount_piasters)) / 100).quantize(Decimal("0.01"))


class ElectroCoV2Adapter:
    def __init__(self, client: httpx.Client, secret: str) -> None:
        self.client = client
        self._secret = secret.encode()

    def _signed(self, method: str, url: str, payload: dict | None = None) -> httpx.Response:
        body = json.dumps(payload).encode() if payload is not None else b""
        timestamp = str(int(time.time()))
        signature = hmac.new(self._secret, timestamp.encode() + b"." + body,
                             hashlib.sha256).hexdigest()
        headers = {"X-Timestamp": timestamp, "X-Signature": signature}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        response = send(self.client, method, url, content=body, headers=headers)
        if response.status_code == 401:
            raise BillerProtocolError("ElectroCo refused our signature (check ELECTROCO_V2_SECRET)")
        return response

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        response = self._signed("POST", "/api/v2/bill-inquiries",
                                {"meterNo": input_values["meter_number"]})
        data = json_of(response)
        if response.status_code == 404:
            raise BillNotFound(BILLER, data.get("errorCode", "E404"),
                               data.get("errorText") or "ElectroCo has no bill for this meter.")
        if response.status_code != 200:
            raise BillerProtocolError(f"inquiry answered HTTP {response.status_code}")
        return BillInquiry(pounds(data["dueAmountPiasters"]), data.get("customerName"),
                           {"period": str(data.get("billingPeriod", ""))})

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        data = json_of(self._signed("POST", "/api/v2/payments", {
            "paymentRef": reference, "meterNo": input_values["meter_number"],
            "amountPiasters": piasters(amount),
        }))
        return self._result(data)

    def query(self, reference: str) -> BillerResult:
        data = json_of(self._signed("GET", f"/api/v2/payments/{reference}"))
        if data.get("result") == "UNKNOWN_REF":
            return BillerResult.refused("NOT_FOUND_AT_BILLER", NOT_RECEIVED_REASON)
        return self._result(data)

    @staticmethod
    def _result(data: dict) -> BillerResult:
        if data.get("result") == "SUCCESS":
            return BillerResult.paid(data.get("txnId"))
        if data.get("result") == "FAILURE":
            return BillerResult.refused(
                f"ELECTROCO_{data.get('errorCode', 'FAILURE')}",
                data.get("errorText") or "ElectroCo refused the payment.",
            )
        raise BillerProtocolError(f"unexpected ElectroCo v2 result {data.get('result')!r}")
