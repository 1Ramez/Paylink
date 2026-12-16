"""Public interface of Reconciliation: what the module needs from other modules."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol, runtime_checkable
from uuid import UUID


@dataclass(frozen=True)
class PaymentView:
    """A payment as Reconciliation sees it (state is one of the 8 payment states)."""

    reference: str
    state: str
    amount: Decimal
    payment_id: UUID


@runtime_checkable
class PaymentQuery(Protocol):
    """Provided by Payment Processing (M2)."""

    def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]: ...
