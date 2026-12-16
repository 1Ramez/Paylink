"""TopUpNet mock biller: REST JSON, async callback.

Run with: uvicorn mock_billers.topupnet:app --port 8003
Control with: POST /_control {"mode": "normal|slow|refuse|duplicate_callback|down", "ms"?, "code"?}

TopUpNet accepts immediately and sends final result via callback.
"""
import asyncio
import logging
import random
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

import httpx
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="TopUpNet Mock", version="1.0.0")

# In-memory state
_mode = "normal"
_delay_ms = 1000  # Callback delay
_refuse_code = "REFUSED"
_send_duplicate_callback = False
_payments: dict[str, dict[str, Any]] = {}


class ControlRequest(BaseModel):
    mode: Literal["normal", "slow", "refuse", "duplicate_callback", "down"]
    ms: int | None = None
    code: str | None = None


class TopUpRequest(BaseModel):
    reference: str
    phone_number: str
    amount: str  # Decimal as string
    callback_url: str


class TopUpResponse(BaseModel):
    accepted: bool
    transaction_id: str | None = None
    code: str | None = None
    message: str | None = None


class StatusResponse(BaseModel):
    status: str  # SUCCESS, FAILED, PENDING, NOT_FOUND
    code: str | None = None
    message: str | None = None


async def _send_callback(
    callback_url: str, reference: str, success: bool, transaction_id: str, duplicate: bool = False
):
    """Send callback to PayLink."""
    await asyncio.sleep(_delay_ms / 1000)

    payload = {
        "reference": reference,
        "status": "SUCCESS" if success else "FAILED",
        "code": "PAID" if success else _refuse_code,
        "message": "Top-up successful" if success else "Top-up failed",
        "transaction_id": transaction_id,
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(callback_url, json=payload, timeout=10)
            logger.info(
                f"Callback sent to {callback_url}: {response.status_code}",
                extra={"reference": reference, "duplicate": duplicate},
            )

            # Send duplicate callback if mode is duplicate_callback
            if _send_duplicate_callback and not duplicate:
                await asyncio.sleep(0.5)  # Short delay before duplicate
                await _send_callback(
                    callback_url, reference, success, transaction_id, duplicate=True
                )
    except Exception as e:
        logger.error(f"Failed to send callback: {e}", extra={"reference": reference})


async def _apply_mode():
    """Apply the current control mode."""
    global _mode

    if _mode == "down":
        raise HTTPException(status_code=503, detail="Service Unavailable")

    if _mode == "refuse":
        return "refuse"

    return None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "biller": "TOPUPNET"}


@app.post("/_control")
def control(request: ControlRequest) -> dict[str, str]:
    """Control mock behavior."""
    global _mode, _delay_ms, _refuse_code, _send_duplicate_callback

    _mode = request.mode
    _send_duplicate_callback = request.mode == "duplicate_callback"
    if request.ms is not None:
        _delay_ms = request.ms
    if request.code is not None:
        _refuse_code = request.code

    logger.info(
        f"TopUpNet control: mode={_mode}, delay={_delay_ms}ms, "
        f"code={_refuse_code}, duplicate={_send_duplicate_callback}"
    )
    return {"status": "ok", "mode": _mode}


@app.post("/topup", response_model=TopUpResponse)
async def topup(request: TopUpRequest, background_tasks: BackgroundTasks) -> TopUpResponse:
    """Accept a top-up request."""
    action = await _apply_mode()

    # Validate phone number format (Egyptian mobile: 01xxxxxxxxx)
    if not request.phone_number.startswith("01") or len(request.phone_number) != 11:
        return TopUpResponse(
            accepted=False,
            code="INVALID_PHONE",
            message="Invalid phone number format",
        )

    # Validate amount
    try:
        amount = Decimal(request.amount)
        if amount < Decimal("5") or amount > Decimal("1000"):
            return TopUpResponse(
                accepted=False,
                code="INVALID_AMOUNT",
                message="Amount must be between 5 and 1000 EGP",
            )
    except Exception:
        return TopUpResponse(
            accepted=False, code="INVALID_AMOUNT", message="Invalid amount format"
        )

    # Check for duplicate
    if request.reference in _payments:
        existing = _payments[request.reference]
        return TopUpResponse(
            accepted=True,
            transaction_id=existing["transaction_id"],
            message="Duplicate request",
        )

    # Accept the request
    transaction_id = f"TN{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}"
    _payments[request.reference] = {
        "transaction_id": transaction_id,
        "phone_number": request.phone_number,
        "amount": request.amount,
        "callback_url": request.callback_url,
        "status": "PENDING",
        "created_at": datetime.utcnow().isoformat(),
    }

    # Determine success (refuse mode fails, otherwise success)
    success = action != "refuse"

    # Schedule callback
    background_tasks.add_task(
        _send_callback, request.callback_url, request.reference, success, transaction_id
    )

    # Update status after callback delay
    async def update_status():
        await asyncio.sleep(_delay_ms / 1000 + 0.1)
        _payments[request.reference]["status"] = "SUCCESS" if success else "FAILED"

    background_tasks.add_task(update_status)

    return TopUpResponse(
        accepted=True,
        transaction_id=transaction_id,
        message="Top-up request accepted. Result will be sent via callback.",
    )


@app.get("/status/{reference}", response_model=StatusResponse)
async def status(reference: str) -> StatusResponse:
    """Query top-up status."""
    if reference not in _payments:
        return StatusResponse(status="NOT_FOUND", code="NOT_FOUND", message="Request not found")

    payment = _payments[reference]
    return StatusResponse(
        status=payment["status"],
        code=payment["status"],
        message=f"Status: {payment['status']}",
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8003)
