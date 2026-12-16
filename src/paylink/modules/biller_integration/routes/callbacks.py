"""POST /callbacks/topupnet: TopUpNet's asynchronous final result (FR-14, the async flow)."""
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from paylink.modules.biller_integration.application.callbacks import HandleCallback
from paylink.modules.biller_integration.infrastructure.callback_log import SqlCallbackLog
from paylink.modules.biller_integration.infrastructure.topupnet import parse_callback
from paylink.modules.biller_integration.routes.dependencies import (
    PaymentResultsFactory,
    get_callback_secret,
    get_clock,
    get_payment_results_factory,
)
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(prefix="/callbacks", tags=["callbacks"])


class CallbackResponse(BaseModel):
    reference: str
    status: str


@router.post("/topupnet")
async def topupnet_callback(
    request: Request,
    factory: Annotated[SessionFactory, Depends(get_session_factory)],
    payments: Annotated[PaymentResultsFactory, Depends(get_payment_results_factory)],
    secret: Annotated[str, Depends(get_callback_secret)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> CallbackResponse:
    """Signed by TopUpNet (X-Timestamp, X-Signature). Answers 200 with status applied,
    ignored (payment already final) or duplicate (already received: ignored and logged)."""
    body = await request.body()
    reference, result = parse_callback(body, request.headers, secret, clock.now())
    with unit_of_work(factory) as session:
        outcome = HandleCallback(SqlCallbackLog(session), payments(session), clock).execute(
            "TOPUPNET", reference, result, _json(body)
        )
    return CallbackResponse(reference=outcome.reference, status=outcome.status)


def _json(body: bytes) -> dict:
    import json

    return json.loads(body)
