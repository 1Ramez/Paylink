"""POST /callbacks/topupnet: TopUpNet's asynchronous final result (FR-14, the async flow)."""
import json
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
from paylink.modules.payment_processing.api import publish_payment_events
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(prefix="/callbacks", tags=["callbacks"])


class CallbackResponse(BaseModel):
    reference: str
    status: str


class _CollectedEvents:
    """Holds payment events until the callback's unit of work has committed."""

    def __init__(self) -> None:
        self.events: list[object] = []

    def publish(self, event: object) -> None:
        self.events.append(event)


@router.post("/topupnet")
async def topupnet_callback(
    request: Request,
    factory: Annotated[SessionFactory, Depends(get_session_factory)],
    payments: Annotated[PaymentResultsFactory, Depends(get_payment_results_factory)],
    secret: Annotated[str, Depends(get_callback_secret)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> CallbackResponse:
    """Signed by TopUpNet (X-Timestamp, X-Signature). Answers 200 with status applied,
    ignored (payment already final) or duplicate (already received: ignored and logged).

    Payment events are collected during the transaction and published only after the commit
    succeeds (as PayBill and RequeryRunner do).
    """
    body = await request.body()
    reference, result = parse_callback(body, request.headers, secret, clock.now())
    events = _CollectedEvents()
    with unit_of_work(factory) as session:
        outcome = HandleCallback(SqlCallbackLog(session), payments(session, events), clock).execute(
            "TOPUPNET", reference, result, json.loads(body)
        )
    publish_payment_events(events.events)
    return CallbackResponse(reference=outcome.reference, status=outcome.status)
