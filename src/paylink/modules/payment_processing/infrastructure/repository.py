"""SqlPaymentRepository: the Payment aggregate in payment and payment_state_history."""
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from paylink.modules.payment_processing.api import StateChange
from paylink.modules.payment_processing.application.pay_bill import DuplicatePayment
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.modules.payment_processing.infrastructure.ids import uuid7
from paylink.modules.payment_processing.infrastructure.models import (
    PaymentRequeryRow,
    PaymentRow,
    PaymentStateHistoryRow,
)


class SqlPaymentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, payment: Payment) -> None:
        """Insert a new payment with its whole history (unique reference and idempotency key)."""
        self.session.add(_row_of(payment))
        try:
            self.session.flush()
        except IntegrityError as error:
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint == "payment_initiator_idempotency_key":
                raise DuplicatePayment(payment.idempotency_key) from error
            raise
        self._insert_history(payment.id, payment.history)

    def lock_by_reference(self, reference: str) -> Payment | None:
        """The payment, row-locked (SELECT ... FOR UPDATE) until the caller's commit."""
        row = self.session.execute(
            select(PaymentRow).where(PaymentRow.reference == reference).with_for_update()
        ).scalar_one_or_none()
        return None if row is None else self._payment_of(row)

    def by_idempotency_key(self, initiator_id: UUID, key: str) -> Payment | None:
        row = self.session.execute(
            select(PaymentRow).where(PaymentRow.initiator_id == initiator_id,
                                     PaymentRow.idempotency_key == key)
        ).scalar_one_or_none()
        return None if row is None else self._payment_of(row)

    def get(self, payment_id: UUID) -> Payment | None:
        row = self.session.get(PaymentRow, payment_id)
        return None if row is None else self._payment_of(row)

    def by_reference(self, reference: str) -> Payment | None:
        """The payment with this reference (read-only lookup for support search, FR-20)."""
        row = self.session.execute(
            select(PaymentRow).where(PaymentRow.reference == reference)
        ).scalar_one_or_none()
        return None if row is None else self._payment_of(row)

    def requeries_for(self, payment_id: UUID) -> list[PaymentRequeryRow]:
        """Re-query commands of a payment, oldest attempt first (support history, FR-20)."""
        return list(self.session.execute(
            select(PaymentRequeryRow)
            .where(PaymentRequeryRow.payment_id == payment_id)
            .order_by(PaymentRequeryRow.attempt)
        ).scalars())

    def list_for(self, user_id: UUID, limit: int, offset: int) -> list[Payment]:
        """Payments the user paid or, as an agent, made; newest first."""
        rows = self.session.execute(
            select(PaymentRow)
            .where((PaymentRow.payer_id == user_id) | (PaymentRow.agent_id == user_id))
            .order_by(PaymentRow.created_at.desc(), PaymentRow.reference)
            .limit(limit).offset(offset)
        ).scalars().all()
        return [self._payment_of(row) for row in rows]

    def save(self, payment: Payment) -> None:
        """Store the new state and append the history rows not stored yet."""
        row = self.session.get(PaymentRow, payment.id)
        if row is None:
            raise LookupError(f"payment {payment.reference} was never added")
        stored = self.session.execute(
            select(func.count()).select_from(PaymentStateHistoryRow)
            .where(PaymentStateHistoryRow.payment_id == payment.id)
        ).scalar_one()
        row.state = payment.state
        row.updated_at = payment.history[-1].occurred_at
        self.session.flush()
        self._insert_history(payment.id, payment.history[stored:])

    def _insert_history(self, payment_id: UUID, changes: list[StateChange]) -> None:
        self.session.add_all(
            PaymentStateHistoryRow(id=uuid7(), payment_id=payment_id, from_state=c.from_state,
                                   to_state=c.to_state, reason=c.reason,
                                   occurred_at=c.occurred_at)
            for c in changes
        )
        self.session.flush()

    def _payment_of(self, row: PaymentRow) -> Payment:
        history = self.session.execute(
            select(PaymentStateHistoryRow)
            .where(PaymentStateHistoryRow.payment_id == row.id)
            .order_by(PaymentStateHistoryRow.occurred_at, PaymentStateHistoryRow.id)
        ).scalars()
        return Payment(
            id=row.id, reference=row.reference, payer_id=row.payer_id, agent_id=row.agent_id,
            service_id=row.service_id, biller_code=row.biller_code,
            bill_amount=row.bill_amount, fee_amount=row.fee_amount, state=row.state,
            history=[StateChange(h.from_state, h.to_state, h.reason, h.occurred_at)
                     for h in history],
            initiator_id=row.initiator_id, idempotency_key=row.idempotency_key,
            request_hash=row.request_hash, input_values=dict(row.input_values),
            fee_rule_id=row.fee_rule_id, fee_rule_version=row.fee_rule_version,
            promotion_id=row.promotion_id,
        )


def _row_of(payment: Payment) -> PaymentRow:
    created_at = payment.history[0].occurred_at
    return PaymentRow(
        id=payment.id, reference=payment.reference, initiator_id=payment.initiator_id,
        idempotency_key=payment.idempotency_key, request_hash=payment.request_hash,
        payer_id=payment.payer_id, agent_id=payment.agent_id, service_id=payment.service_id,
        biller_code=payment.biller_code, input_values=payment.input_values,
        bill_amount=payment.bill_amount, fee_amount=payment.fee_amount,
        total_amount=payment.total_amount, fee_rule_id=payment.fee_rule_id,
        fee_rule_version=payment.fee_rule_version, promotion_id=payment.promotion_id,
        state=payment.state, created_at=created_at, updated_at=payment.history[-1].occurred_at,
    )
