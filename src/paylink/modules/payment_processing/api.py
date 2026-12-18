"""Public interface of Payment Processing (M2). Other modules import ONLY this file.

PaymentResults is used by Biller Integration (M3) for TopUpNet callbacks and by re-queries.
This module also implements reconciliation.api.PaymentQuery (written by M4) for Reconciliation.
Fake for tests: tests/fakes/payment_results.py.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from paylink.events.bus import EventPublisher
    from paylink.modules.reconciliation.api import PaymentQuery

PAYMENT_STATES = (
    "Initiated", "FundsHeld", "SentToBiller", "Unknown", "Completed", "Failed", "Rejected",
    "Refunded",
)
FINAL_STATES = ("Completed", "Rejected", "Refunded")

Outcome = Literal["PAID", "REFUSED"]
Source = Literal["callback", "requery", "settlement", "direct"]


@runtime_checkable
class PaymentResults(Protocol):
    def apply_biller_result(
        self, reference: str, outcome: Outcome, source: Source, code: str | None,
        reason: str | None,
    ) -> Literal["applied", "ignored"]:
        """A late biller result for a payment in SentToBiller or Unknown.

        PAID: Completed, the hold is captured and the fee income recorded. REFUSED: Failed, the
        hold is released, then Refunded. Runs in the caller's unit of work. On a payment already
        final (or unknown reference) it changes nothing, logs and returns "ignored" (hard case 6).
        """
        ...


@dataclass(frozen=True)
class StateChange:
    from_state: str | None
    to_state: str
    reason: str
    occurred_at: datetime


@dataclass(frozen=True)
class PaymentSummary:
    payment_id: UUID
    reference: str
    payer_id: UUID
    agent_id: UUID | None
    service_id: UUID
    biller_code: str
    bill_amount: Decimal
    fee_amount: Decimal
    total_amount: Decimal
    state: str
    created_at: datetime
    history: tuple[StateChange, ...]


def payment_results_for(
    session: "Session", publisher: "EventPublisher | None" = None
) -> PaymentResults:
    """The real PaymentResults in the caller's session (wallet, payments and events together).

    `publisher` can be a collecting publisher so the caller publishes the events only after its
    unit of work commits (as PayBill and RequeryRunner do).
    """
    from paylink.modules.payment_processing.application.results import ApplyBillerResult
    from paylink.modules.payment_processing.infrastructure.wiring import results_dependencies

    return ApplyBillerResult(*results_dependencies(session, publisher))


def publish_payment_events(events: "list[object]") -> None:
    """Publish payment events after the caller's transaction has committed."""
    from paylink.modules.payment_processing.infrastructure.wiring import event_publisher

    publisher = event_publisher()
    for event in events:
        publisher.publish(event)


def payment_query_for_worker() -> "PaymentQuery":
    """Build the worker-safe query exposed to Reconciliation."""
    from paylink.modules.payment_processing.infrastructure.payment_query import (
        SessionPaymentQuery,
    )
    from paylink.shared.db import get_session_factory

    return SessionPaymentQuery(get_session_factory())
