"""AquaCo mock biller: SOAP-style XML, 2-4 second responses.

Run with: uvicorn mock_billers.aquaco:app --port 8002
Control with: POST /_control {"mode": "normal|slow|refuse|down", "ms"?, "code"?}
"""
import asyncio
import logging
import random
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AquaCo Mock", version="1.0.0")

# In-memory state
_mode = "normal"
_delay_ms = 2500  # Default 2.5 second delay (AquaCo is slow)
_refuse_code = "SYSTEM_ERROR"
_payments: dict[str, dict[str, Any]] = {}

# Sample customer data (account_number -> customer)
_customers = {
    "WA12345678": {"name": "Ahmed Hassan", "balance": Decimal("150.00")},
    "WA87654321": {"name": "Fatma Ali", "balance": Decimal("75.50")},
    "WA55555555": {"name": "Mohamed Ibrahim", "balance": Decimal("200.00")},
}


class ControlRequest(BaseModel):
    mode: Literal["normal", "slow", "refuse", "duplicate_callback", "down"]
    ms: int | None = None
    code: str | None = None


def _make_xml_response(success: bool, **kwargs) -> str:
    """Generate SOAP-style XML response."""
    if success:
        content_parts = ["<Success>true</Success>"]
        for key, value in kwargs.items():
            content_parts.append(f"<{key}>{value}</{key}>")
    else:
        content_parts = [
            "<Success>false</Success>",
            f"<ErrorCode>{kwargs.get('code', 'UNKNOWN')}</ErrorCode>",
            f"<ErrorMessage>{kwargs.get('message', 'Unknown error')}</ErrorMessage>",
        ]

    content = "\n    ".join(content_parts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Envelope>
  <Body>
    <Response>
      {content}
    </Response>
  </Body>
</Envelope>"""


async def _apply_mode():
    """Apply the current control mode (delay or error)."""
    global _mode, _delay_ms, _refuse_code

    if _mode == "down":
        raise HTTPException(status_code=503, detail="Service Unavailable")

    # AquaCo always has some delay (2-4 seconds typical)
    base_delay = _delay_ms if _mode == "slow" else random.randint(2000, 4000)
    await asyncio.sleep(base_delay / 1000)

    if _mode == "refuse":
        return _refuse_code
    return None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "biller": "AQUACO"}


@app.post("/_control")
def control(request: ControlRequest) -> dict[str, str]:
    """Control mock behavior (JSON endpoint)."""
    global _mode, _delay_ms, _refuse_code

    _mode = request.mode
    if request.ms is not None:
        _delay_ms = request.ms
    if request.code is not None:
        _refuse_code = request.code

    logger.info(f"AquaCo control: mode={_mode}, delay={_delay_ms}ms, code={_refuse_code}")
    return {"status": "ok", "mode": _mode}


@app.post("/soap/inquiry")
async def inquiry(request: Request) -> Response:
    """Query bill amount (SOAP XML)."""
    refuse_code = await _apply_mode()
    if refuse_code:
        return Response(
            content=_make_xml_response(False, code=refuse_code, message="Refused by control"),
            media_type="application/xml",
        )

    # Parse XML request
    import xml.etree.ElementTree as ET

    body = await request.body()
    try:
        root = ET.fromstring(body.decode())
        account_number = root.findtext(".//AccountNumber", "")
    except Exception:
        return Response(
            content=_make_xml_response(False, code="INVALID_XML", message="Invalid XML request"),
            media_type="application/xml",
        )

    customer = _customers.get(account_number)
    if not customer:
        return Response(
            content=_make_xml_response(
                False, code="INVALID_ACCOUNT", message="Account not found"
            ),
            media_type="application/xml",
        )

    return Response(
        content=_make_xml_response(
            True,
            Amount=str(customer["balance"]),
            CustomerName=customer["name"],
        ),
        media_type="application/xml",
    )


@app.post("/soap/pay")
async def pay(request: Request) -> Response:
    """Process payment (SOAP XML)."""
    refuse_code = await _apply_mode()
    if refuse_code:
        return Response(
            content=_make_xml_response(False, code=refuse_code, message="Refused by control"),
            media_type="application/xml",
        )

    # Parse XML request
    import xml.etree.ElementTree as ET

    body = await request.body()
    try:
        root = ET.fromstring(body.decode())
        reference = root.findtext(".//Reference", "")
        account_number = root.findtext(".//AccountNumber", "")
        amount_str = root.findtext(".//Amount", "0")
        amount = Decimal(amount_str)
    except Exception:
        return Response(
            content=_make_xml_response(False, code="INVALID_XML", message="Invalid XML request"),
            media_type="application/xml",
        )

    # Check for duplicate
    if reference in _payments:
        existing = _payments[reference]
        if existing["success"]:
            return Response(
                content=_make_xml_response(True, TransactionId=existing["transaction_id"]),
                media_type="application/xml",
            )
        else:
            return Response(
                content=_make_xml_response(
                    False, code=existing.get("code", "DUPLICATE"), message="Duplicate"
                ),
                media_type="application/xml",
            )

    customer = _customers.get(account_number)
    if not customer:
        _payments[reference] = {"success": False, "code": "INVALID_ACCOUNT"}
        return Response(
            content=_make_xml_response(
                False, code="INVALID_ACCOUNT", message="Account not found"
            ),
            media_type="application/xml",
        )

    if amount > customer["balance"]:
        _payments[reference] = {"success": False, "code": "OVERPAYMENT"}
        return Response(
            content=_make_xml_response(
                False, code="OVERPAYMENT", message="Amount exceeds bill"
            ),
            media_type="application/xml",
        )

    # Success
    transaction_id = f"AC{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}"
    _payments[reference] = {
        "success": True,
        "transaction_id": transaction_id,
        "account_number": account_number,
        "amount": str(amount),
        "paid_at": datetime.utcnow().isoformat(),
    }

    # Reduce customer balance
    customer["balance"] -= amount

    return Response(
        content=_make_xml_response(True, TransactionId=transaction_id),
        media_type="application/xml",
    )


@app.post("/soap/status")
async def status(request: Request) -> Response:
    """Query payment status (SOAP XML)."""
    refuse_code = await _apply_mode()
    if refuse_code:
        return Response(
            content=_make_xml_response(False, code=refuse_code, message="Refused by control"),
            media_type="application/xml",
        )

    # Parse XML request
    import xml.etree.ElementTree as ET

    body = await request.body()
    try:
        root = ET.fromstring(body.decode())
        reference = root.findtext(".//Reference", "")
    except Exception:
        return Response(
            content=_make_xml_response(False, code="INVALID_XML", message="Invalid XML request"),
            media_type="application/xml",
        )

    if reference not in _payments:
        return Response(
            content=_make_xml_response(False, code="NOT_FOUND", message="Payment not found"),
            media_type="application/xml",
        )

    payment = _payments[reference]
    if payment["success"]:
        return Response(
            content=_make_xml_response(True, Status="PAID"),
            media_type="application/xml",
        )
    else:
        return Response(
            content=_make_xml_response(
                False, code=payment.get("code"), message="Payment refused"
            ),
            media_type="application/xml",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8002)
