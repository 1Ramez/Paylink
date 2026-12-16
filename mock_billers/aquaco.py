"""AquaCo mock: water bills, SOAP-style XML over HTTP, slow (2 to 4 s, AQUACO_LATENCY_MS),
its own field names and numeric result codes. Refuses payments above the bill amount.

Result codes: 0 OK, 10 account not found, 31 amount exceeds bill, 40 account suspended,
99 system error.
"""
import uuid
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

from fastapi import FastAPI, Request
from fastapi.responses import Response

from mock_billers.common import MockState, demo_amount, install_common, latency_from_env

BILLER = "AQUACO"
MESSAGES = {
    "0": "OK",
    "10": "Account not found",
    "31": "Amount exceeds the bill amount",
    "40": "Account suspended",
    "99": "System error",
}


def envelope(operation: str, **values: str) -> Response:
    root = ET.Element("Envelope")
    body = ET.SubElement(ET.SubElement(root, "Body"), operation)
    for name, value in values.items():
        ET.SubElement(body, name).text = value
    return Response(ET.tostring(root, encoding="unicode"), media_type="text/xml")


def result(operation: str, code: str, **values: str) -> Response:
    return envelope(operation, ResultCode=code, ResultMessage=MESSAGES.get(code, "Error"),
                    **values)


def create_app() -> FastAPI:
    app = FastAPI(title="AquaCo mock")
    state = MockState(base_latency_ms=latency_from_env("AQUACO_LATENCY_MS", (2000, 4000)))
    app.state.mock = state
    install_common(app, state, BILLER)
    receipts: dict[str, tuple[str, str]] = {}  # reference -> (result code, receipt)

    @app.post("/soap")
    async def soap(request: Request) -> Response:
        try:
            operation = ET.fromstring(await request.body()).find("Body")[0]
        except (ET.ParseError, TypeError, IndexError):
            return Response("<Fault>Malformed request</Fault>", 400, media_type="text/xml")
        values = {child.tag: (child.text or "") for child in operation}
        account = values.get("AccountNo", "")

        if operation.tag == "GetBill":
            due = demo_amount(account)
            if due is None:
                return result("GetBillResponse", "10", AccountNo=account)
            return result("GetBillResponse", "0", AccountNo=account,
                          SubscriberName="Demo Subscriber", DueAmount=f"{due:.2f}")

        if operation.tag == "PayBill":
            ref = values.get("PaymentRef", "")
            if ref in receipts:
                code, receipt = receipts[ref]
                return result("PayBillResponse", code, PaymentRef=ref, ReceiptNo=receipt)
            try:
                amount = Decimal(values.get("Amount", ""))
            except InvalidOperation:
                return result("PayBillResponse", "99", PaymentRef=ref)
            due = demo_amount(account)
            if state.control.mode == "refuse":
                code = state.control.code or "40"
            elif due is None:
                code = "10"
            elif amount > due:
                code = "31"
            else:
                code = "0"
            receipt = "AQ-" + uuid.uuid4().hex[:8].upper() if code == "0" else ""
            receipts[ref] = (code, receipt)
            state.record(ref, amount, "PAID" if code == "0" else "REFUSED")
            return result("PayBillResponse", code, PaymentRef=ref, ReceiptNo=receipt)

        if operation.tag == "GetPaymentStatus":
            ref = values.get("PaymentRef", "")
            if ref not in receipts:
                return envelope("GetPaymentStatusResponse", PaymentRef=ref, Status="UNKNOWN_REF")
            code, receipt = receipts[ref]
            return envelope("GetPaymentStatusResponse", PaymentRef=ref,
                            Status="PAID" if code == "0" else "FAILED", ResultCode=code,
                            ResultMessage=MESSAGES.get(code, "Error"), ReceiptNo=receipt)

        return Response("<Fault>Unknown operation</Fault>", 400, media_type="text/xml")

    return app


app = create_app()
