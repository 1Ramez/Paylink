"""Bill inquiry route."""
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from paylink.modules.biller_catalog.api import catalog_for
from paylink.modules.biller_integration.api import billers_for
from paylink.modules.fees_commissions.api import Fees, default_rules_provider
from paylink.shared.auth import CurrentActor
from paylink.shared.clock import SystemClock
from paylink.shared.db import get_session_factory

router = APIRouter(prefix="/billers", tags=["billers"])


def get_session() -> Session:
    return get_session_factory()()


class InquiryRequest(BaseModel):
    """Bill inquiry request."""

    service_id: UUID
    inputs: dict[str, Any]


class InquiryResponse(BaseModel):
    """Bill inquiry response (US-17)."""

    success: bool
    bill_amount: Decimal | None = None
    fee: Decimal | None = None
    total: Decimal | None = None
    details: dict | None = None
    code: str
    reason: str


@router.post("/inquiry", response_model=InquiryResponse)
def inquire_bill(
    request: InquiryRequest,
    actor: CurrentActor,
    session: Annotated[Session, Depends(get_session)],
) -> InquiryResponse:
    """Perform a bill inquiry (US-17).

    Returns the bill amount, fee, and total before payment.
    """
    # Get service info
    catalog = catalog_for(session)
    service_info = catalog.get_service_for_payment(request.service_id)

    # Validate inputs
    catalog.validate_inputs(request.service_id, request.inputs)

    # Query the biller
    billers = billers_for()
    result = billers.inquire(
        request.service_id, service_info.biller_code, request.inputs
    )

    if not result.success:
        return InquiryResponse(
            success=False,
            code=result.code,
            reason=result.reason,
        )

    # For billers without inquiry (TopUpNet, NetCo), bill_amount is None
    if result.bill_amount is None:
        return InquiryResponse(
            success=True,
            bill_amount=None,
            fee=None,
            total=None,
            details=result.details,
            code=result.code,
            reason=result.reason,
        )

    # Calculate fee (use fake fees until M1 provides real implementation)
    from tests.fakes.fees import FakeFees

    fees = FakeFees()
    clock = SystemClock()
    quote = fees.quote(
        request.service_id,
        service_info.biller_code,
        service_info.category,
        result.bill_amount,
        clock.now(),
    )

    return InquiryResponse(
        success=True,
        bill_amount=result.bill_amount,
        fee=quote.fee,
        total=quote.total,
        details=result.details,
        code="OK",
        reason="Inquiry successful",
    )
