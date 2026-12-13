"""Events published by Payment Processing and by the settlement file watcher."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class PaymentEvent:
    """Fields shared by every payment event."""

    payment_id: UUID
    reference: str
    payer_id: UUID
    biller_code: str
    amount: Decimal
    occurred_at: datetime


@dataclass(frozen=True)
class PaymentCompleted(PaymentEvent):
    """The biller confirmed the payment."""


@dataclass(frozen=True)
class PaymentFailed(PaymentEvent):
    """The biller refused the payment; `reason` is a message for the customer."""

    reason: str


@dataclass(frozen=True)
class PaymentUnknown(PaymentEvent):
    """The biller did not answer in time; the payment waits for a re-query."""


@dataclass(frozen=True)
class SettlementFileReceived:
    """A biller's settlement file for one business date is ready to reconcile."""

    biller_code: str
    business_date: date
    file_path: str
