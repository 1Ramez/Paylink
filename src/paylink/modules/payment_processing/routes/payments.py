"""POST /payments, GET /payments/{id}, GET /payments (FR-9..FR-14, FR-17, US-1..US-3)."""
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import BaseModel, Field

from paylink.modules.biller_integration.api import Billers, default_billers
from paylink.modules.payment_processing.application.pay_bill import PaymentOutcome
from paylink.modules.payment_processing.infrastructure.repository import SqlPaymentRepository
from paylink.modules.payment_processing.infrastructure.wiring import pay_bill_for
from paylink.shared.auth import CurrentActor, Role
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work
from paylink.shared.errors import DomainError

router = APIRouter(tags=["payments"])


def get_billers() -> Billers:
    """Overridden in tests with FakeBillers or the mock billers."""
    return default_billers()


class PaymentRequest(BaseModel):
    service_id: UUID
    input_values: dict[str, str] = Field(examples=[{"meter_number": "12345678"}])
    bill_amount: Decimal = Field(gt=0, decimal_places=2)
    customer_id: UUID | None = Field(default=None, description="Agents only: who pays.")


class PaymentResponse(BaseModel):
    payment_id: UUID
    reference: str
    state: str
    bill_amount: Decimal
    fee_amount: Decimal
    total_amount: Decimal
    currency: str = "EGP"
    message: str

    @classmethod
    def of(cls, outcome: PaymentOutcome) -> "PaymentResponse":
        return cls(payment_id=outcome.payment_id, reference=outcome.reference,
                   state=outcome.state, bill_amount=outcome.bill_amount,
                   fee_amount=outcome.fee_amount, total_amount=outcome.total_amount,
                   message=outcome.message)


Factory = Annotated[SessionFactory, Depends(get_session_factory)]


@router.post("/payments", status_code=201, responses={202: {"model": PaymentResponse}})
def pay(
    body: PaymentRequest, actor: CurrentActor, factory: Factory, response: Response,
    billers: Annotated[Billers, Depends(get_billers)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1,
                                           max_length=100)],
) -> PaymentResponse:
    """201 when the payment is final (Completed, Rejected, Refunded); 202 "Your payment is being
    processed" when it waits for the biller. The same key and body replay the first answer."""
    outcome = pay_bill_for(factory, billers).execute(
        actor, idempotency_key, body.service_id, body.input_values, body.bill_amount,
        body.customer_id)
    response.status_code = outcome.status_code
    return PaymentResponse.of(outcome)


@router.get("/payments/{payment_id}")
def get_payment(payment_id: UUID, actor: CurrentActor, factory: Factory) -> PaymentResponse:
    """The payer, the agent who made it, or SUPPORT/ADMIN."""
    with unit_of_work(factory) as session:
        payment = SqlPaymentRepository(session).get(payment_id)
    if payment is None or not (actor.is_staff or actor.user_id in (payment.payer_id,
                                                                    payment.agent_id)):
        raise DomainError("PAYMENT_NOT_FOUND", "No such payment.", 404,
                          {"payment_id": str(payment_id)})
    return PaymentResponse.of(PaymentOutcome.of(payment))


@router.get("/payments")
def list_payments(
    actor: CurrentActor, factory: Factory,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PaymentResponse]:
    if actor.role not in (Role.CUSTOMER, Role.AGENT):
        raise DomainError("FORBIDDEN", "Staff search payments through support tools.", 403)
    with unit_of_work(factory) as session:
        payments = SqlPaymentRepository(session).list_for(actor.user_id, limit, offset)
    return [PaymentResponse.of(PaymentOutcome.of(p)) for p in payments]
