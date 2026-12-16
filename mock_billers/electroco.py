"""ElectroCo mock biller: REST JSON, immediate confirmation.

Run with: uvicorn mock_billers.electroco:app --port 8001
Control with: POST /_control {"mode": "normal|slow|refuse|down", "ms"?, "code"?}

ElectroCo v2 uses piasters (100 piasters = 1 EGP).
"""
import asyncio
import logging
import random
from datetime import datetime
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="ElectroCo Mock", version="2.0.0")

# In-memory state
_mode = "normal"
_delay_ms = 0
_refuse_code = "REFUSED"
_payments: dict[str, dict[str, Any]] = {}

# Sample customer data (meter_number -> customer)
_customers = {
    "1234567890": {"name": "Ahmed Hassan", "balance_piasters": 35000},
    "0987654321": {"name": "Fatma Ali", "balance_piasters": 15000},
    "5555555555": {"name": "Mohamed Ibrahim", "balance_piasters": 50000},
}


class ControlRequest(BaseModel):
    mode: Literal["normal", "slow", "refuse", "duplicate_callback", "down"]
    ms: int | None = None
    code: str | None = None


class InquiryRequest(BaseModel):
    meter_number: str


class InquiryResponse(BaseModel):
    success: bool
    amount_piasters: int | None = None
    customer_name: str | None = None
    code: str | None = None
    message: str | None = None


class PayRequest(BaseModel):
    reference: str
    meter_number: str
    amount_piasters: int


class PayResponse(BaseModel):
    success: bool
    code: str | None = None
    message: str | None = None
    transaction_id: str | None = None


class StatusResponse(BaseModel):
    status: str  # PAID, REFUSED, NOT_FOUND, PENDING
    code: str | None = None
    message: str | None = None


async def _apply_mode():
    """Apply the current control mode (delay or error)."""
    global _mode, _delay_ms, _refuse_code

    if _mode == "down":
        raise HTTPException(status_code=503, detail="Service Unavailable")

    if _mode == "slow" and _delay_ms > 0:
        await asyncio.sleep(_delay_ms / 1000)

    if _mode == "refuse":
        return _refuse_code
    return None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "biller": "ELECTROCO"}


@app.post("/_control")
def control(request: ControlRequest) -> dict[str, str]:
    """Control mock behavior."""
    global _mode, _delay_ms, _refuse_code

    _mode = request.mode
    if request.ms is not None:
        _delay_ms = request.ms
    if request.code is not None:
        _refuse_code = request.code

    logger.info(f"ElectroCo control: mode={_mode}, delay={_delay_ms}ms, code={_refuse_code}")
    return {"status": "ok", "mode": _mode}


@app.post("/inquiry", response_model=InquiryResponse)
async def inquiry(request: InquiryRequest) -> InquiryResponse:
    """Query bill amount for a meter number."""
    refusal_code = await _apply_mode()
    if refusal_code:
        return InquiryResponse(
            success=False, code=refusal_code, message="Refused by control mode"
        )

    customer = _customers.get(request.meter_number)
    if not customer:
        return InquiryResponse(
            success=False,
            code="INVALID_METER",
            message="Meter number not found",
        )

    return InquiryResponse(
        success=True,
        amount_piasters=customer["balance_piasters"],
        customer_name=customer["name"],
    )


@app.post("/pay", response_model=PayResponse)
async def pay(request: PayRequest) -> PayResponse:
    """Process a payment."""
    refusal_code = await _apply_mode()
    if refusal_code:
        return PayResponse(
            success=False, code=refusal_code, message="Refused by control mode"
        )

    # Check for duplicate
    if request.reference in _payments:
        existing = _payments[request.reference]
        return PayResponse(
            success=existing["success"],
            code=existing.get("code"),
            message="Duplicate payment",
            transaction_id=existing.get("transaction_id"),
        )

    customer = _customers.get(request.meter_number)
    if not customer:
        _payments[request.reference] = {"success": False, "code": "INVALID_METER"}
        return PayResponse(success=False, code="INVALID_METER", message="Meter number not found")

    if request.amount_piasters > customer["balance_piasters"]:
        _payments[request.reference] = {"success": False, "code": "OVERPAYMENT"}
        return PayResponse(
            success=False, code="OVERPAYMENT", message="Amount exceeds bill"
        )

    # Success
    transaction_id = f"EC{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}"
    _payments[request.reference] = {
        "success": True,
        "transaction_id": transaction_id,
        "meter_number": request.meter_number,
        "amount_piasters": request.amount_piasters,
        "paid_at": datetime.utcnow().isoformat(),
    }

    # Reduce customer balance
    customer["balance_piasters"] -= request.amount_piasters

    return PayResponse(success=True, transaction_id=transaction_id)


@app.get("/status/{reference}", response_model=StatusResponse)
async def status(reference: str) -> StatusResponse:
    """Query payment status."""
    refusal_code = await _apply_mode()
    if refusal_code:
        return StatusResponse(
            status="REFUSED", code=refusal_code, message="Refused by control mode"
        )

    if reference not in _payments:
        return StatusResponse(status="NOT_FOUND", code="NOT_FOUND", message="Payment not found")

    payment = _payments[reference]
    if payment["success"]:
        return StatusResponse(status="PAID", code="PAID", message="Payment successful")
    else:
        return StatusResponse(
            status="REFUSED", code=payment.get("code"), message="Payment refused"
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
