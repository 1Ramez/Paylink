"""POST /inquiries: bill amount, fee and total before paying (FR-8, US-17)."""
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from paylink.modules.biller_catalog.api import catalog_for
from paylink.modules.biller_integration.api import Billers
from paylink.modules.biller_integration.application.inquiry import InquireBill
from paylink.modules.biller_integration.routes.dependencies import (
    FeesFactory,
    get_billers,
    get_clock,
    get_fees_factory,
)
from paylink.shared.auth import CurrentActor
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(tags=["billers"])


class InquiryRequest(BaseModel):
    service_id: UUID
    input_values: dict[str, str] = Field(examples=[{"meter_number": "12345678"}])
    amount: Decimal | None = Field(
        default=None, gt=0, decimal_places=2,
        description="Only for services without a bill (mobile top-up).",
    )


class InquiryResponse(BaseModel):
    service_id: UUID
    biller_code: str
    bill_amount: Decimal
    fee: Decimal
    total: Decimal
    currency: str = "EGP"
    promotion_applied: bool
    customer_name: str | None
    details: dict[str, str]


@router.post("/inquiries")
def inquire(
    body: InquiryRequest,
    actor: CurrentActor,
    factory: Annotated[SessionFactory, Depends(get_session_factory)],
    billers: Annotated[Billers, Depends(get_billers)],
    fees: Annotated[FeesFactory, Depends(get_fees_factory)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> InquiryResponse:
    """Ask the biller what is owed; answers 404 BILL_NOT_FOUND, 503 BILLER_UNAVAILABLE or
    504 BILLER_TIMEOUT when the biller cannot answer. Nothing is held or charged."""
    with unit_of_work(factory) as session:
        quote = InquireBill(catalog_for(session), billers, fees(session), clock).execute(
            body.service_id, body.input_values, body.amount
        )
    return InquiryResponse(
        service_id=quote.service_id, biller_code=quote.biller_code,
        bill_amount=quote.bill_amount, fee=quote.fee, total=quote.total,
        promotion_applied=quote.promotion_applied, customer_name=quote.customer_name,
        details=quote.details,
    )
