"""Callback routes for async billers (TopUpNet)."""
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from paylink.modules.biller_integration.api import billers_for

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/callbacks", tags=["callbacks"])


class TopUpNetCallbackRequest(BaseModel):
    """TopUpNet callback payload."""

    reference: str
    status: str  # SUCCESS or FAILED
    code: str | None = None
    message: str | None = None
    transaction_id: str | None = None


class CallbackResponse(BaseModel):
    """Response to callback."""

    received: bool
    message: str


@router.post("/topupnet", response_model=CallbackResponse)
def topupnet_callback(request: TopUpNetCallbackRequest) -> CallbackResponse:
    """Receive callback from TopUpNet.

    TopUpNet sends the final result here after accepting a payment.
    Duplicate callbacks are ignored (US-19, hard case #6).
    """
    logger.info(
        f"TopUpNet callback received: ref={request.reference}, status={request.status}",
        extra={"reference": request.reference, "status": request.status},
    )

    billers = billers_for()
    result = billers.handle_callback(
        "TOPUPNET",
        {
            "reference": request.reference,
            "status": request.status,
            "code": request.code,
            "message": request.message,
            "transaction_id": request.transaction_id,
        },
    )

    if result.duplicate:
        logger.info(
            f"Duplicate TopUpNet callback ignored: ref={request.reference}",
            extra={"reference": request.reference},
        )

    # Always return success to TopUpNet (don't retry)
    return CallbackResponse(received=True, message="Callback processed")
