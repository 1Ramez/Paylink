"""In-memory payment storage and unit of work for PayBill tests (no database)."""
import copy
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from paylink.modules.payment_processing.domain.payment import Payment

NOT_COUNTED = ("Rejected", "Failed", "Refunded")


class InMemoryPayments:
    def __init__(self) -> None:
        self.committed: dict[str, Payment] = {}
        self.pending: dict[str, Payment] = {}

    # repository
    def add(self, payment: Payment) -> None:
        self.pending[payment.reference] = payment

    def save(self, payment: Payment) -> None:
        self.pending[payment.reference] = payment

    def lock_by_reference(self, reference: str) -> Payment | None:
        found = self.pending.get(reference) or self.committed.get(reference)
        return copy.deepcopy(found)

    def by_idempotency_key(self, initiator_id: UUID, key: str) -> Payment | None:
        for payment in {**self.committed, **self.pending}.values():
            if (payment.initiator_id, payment.idempotency_key) == (initiator_id, key):
                return copy.deepcopy(payment)
        return None

    def get(self, payment_id: UUID) -> Payment | None:
        for payment in self.committed.values():
            if payment.id == payment_id:
                return copy.deepcopy(payment)
        return None

    def list_for(self, user_id: UUID, limit: int, offset: int) -> list[Payment]:
        mine = [p for p in self.committed.values() if user_id in (p.payer_id, p.agent_id)]
        return mine[offset:offset + limit]

    # PaymentActivity
    def total_today(self, payer_id: UUID, at: datetime) -> Decimal:
        return sum((p.bill_amount for p in self.committed.values()
                    if p.payer_id == payer_id and p.state not in NOT_COUNTED), Decimal("0.00"))

    def count_since(self, payer_id: UUID, since: datetime) -> int:
        return sum(1 for p in self.committed.values()
                   if p.payer_id == payer_id and p.history[0].occurred_at >= since)

    def commit(self) -> None:
        self.committed.update(self.pending)
        self.pending.clear()

    def rollback(self) -> None:
        self.pending.clear()


def in_memory_uow(payments: InMemoryPayments, make_tools):
    """make_tools(payments) -> PaymentTools; commits the in-memory changes on success."""

    @contextmanager
    def unit_of_work():
        try:
            yield make_tools(payments)
            payments.commit()
        except BaseException:
            payments.rollback()
            raise

    return unit_of_work
