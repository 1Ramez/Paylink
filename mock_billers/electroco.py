"""ElectroCo mock: electricity bills, REST JSON, fast, payment confirmed at once.

v1 (Phase 1 contract): amounts in pounds as strings, snake_case fields.
v2 (Phase 2 change request): new field names, amounts in piasters (integers), and every
request signed: X-Timestamp and X-Signature = HMAC-SHA256(secret, timestamp + "." + body).
Both versions run side by side, as a real biller would during a migration.
"""
import json
import os
import uuid
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from mock_billers.common import MockState, demo_amount, install_common, latency_from_env
from mock_billers.signing import verify

BILLER = "ELECTROCO"


class InquiryV1(BaseModel):
    meter_number: str


class PaymentV1(BaseModel):
    reference: str
    meter_number: str
    amount: Decimal


def create_app(secret: str | None = None) -> FastAPI:
    secret = secret or os.environ.get("ELECTROCO_V2_SECRET", "electroco-dev-secret")
    app = FastAPI(title="ElectroCo mock")
    state = MockState(base_latency_ms=latency_from_env("ELECTROCO_LATENCY_MS", (0, 0)))
    app.state.mock = state
    install_common(app, state, BILLER)
    transactions: dict[str, str] = {}

    def pay(reference: str, meter: str, amount: Decimal) -> tuple[bool, str, str]:
        """Returns (paid, error_code or transaction id, message). Same reference, same answer."""
        known = state.payments.get(reference)
        if known:
            if known.status == "PAID":
                return True, transactions[reference], "paid"
            return False, transactions[reference], "refused"
        if state.control.mode == "refuse":
            code = state.control.code or "E500"
            transactions[reference] = code
            state.record(reference, amount, "REFUSED")
            return False, code, "Payment refused by ElectroCo."
        if demo_amount(meter) is None:
            transactions[reference] = "E404"
            state.record(reference, amount, "REFUSED")
            return False, "E404", "Unknown meter number."
        transactions[reference] = "EC-" + uuid.uuid4().hex[:10].upper()
        state.record(reference, amount, "PAID")
        return True, transactions[reference], "paid"

    # ---------------- v1 ----------------
    @app.post("/api/v1/bills/inquiry")
    def inquiry_v1(body: InquiryV1):
        due = demo_amount(body.meter_number)
        if due is None:
            return JSONResponse({"error_code": "E404", "message": "Unknown meter number."}, 404)
        return {"meter_number": body.meter_number, "customer_name": "Demo Customer",
                "amount_due": f"{due:.2f}", "period": "2026-11"}

    @app.post("/api/v1/payments")
    def payment_v1(body: PaymentV1):
        paid, value, message = pay(body.reference, body.meter_number, body.amount)
        if paid:
            return {"status": "PAID", "reference": body.reference, "transaction_id": value}
        return JSONResponse(
            {"status": "REJECTED", "reference": body.reference, "error_code": value,
             "message": message}, 422,
        )

    @app.get("/api/v1/payments/{reference}")
    def status_v1(reference: str):
        known = state.payments.get(reference)
        if not known:
            return {"reference": reference, "status": "NOT_FOUND"}
        return {"reference": reference, "status": "PAID" if known.status == "PAID" else "REJECTED",
                "transaction_id": transactions[reference]}

    # ---------------- v2 ----------------
    async def signed_json(request: Request) -> dict | JSONResponse:
        body = await request.body()
        timestamp = request.headers.get("X-Timestamp", "")
        if not verify(secret, timestamp, body, request.headers.get("X-Signature", "")):
            return JSONResponse({"errorCode": "AUTH01", "errorText": "Bad signature."}, 401)
        return json.loads(body or b"{}")

    @app.post("/api/v2/bill-inquiries")
    async def inquiry_v2(request: Request):
        data = await signed_json(request)
        if isinstance(data, JSONResponse):
            return data
        due = demo_amount(str(data.get("meterNo", "")))
        if due is None:
            return JSONResponse({"errorCode": "E404", "errorText": "Unknown meter."}, 404)
        return {"meterNo": data["meterNo"], "customerName": "Demo Customer",
                "dueAmountPiasters": int(due * 100), "billingPeriod": "2026-11"}

    @app.post("/api/v2/payments")
    async def payment_v2(request: Request):
        data = await signed_json(request)
        if isinstance(data, JSONResponse):
            return data
        amount = Decimal(int(data["amountPiasters"])) / 100
        paid, value, message = pay(str(data["paymentRef"]), str(data["meterNo"]), amount)
        if paid:
            return {"result": "SUCCESS", "paymentRef": data["paymentRef"], "txnId": value}
        return {"result": "FAILURE", "paymentRef": data["paymentRef"], "errorCode": value,
                "errorText": message}

    @app.get("/api/v2/payments/{payment_ref}")
    async def status_v2(payment_ref: str, request: Request):
        data = await signed_json(request)
        if isinstance(data, JSONResponse):
            return data
        known = state.payments.get(payment_ref)
        if not known:
            return {"paymentRef": payment_ref, "result": "UNKNOWN_REF"}
        return {"paymentRef": payment_ref,
                "result": "SUCCESS" if known.status == "PAID" else "FAILURE",
                "txnId": transactions[payment_ref]}

    return app


app = create_app()
