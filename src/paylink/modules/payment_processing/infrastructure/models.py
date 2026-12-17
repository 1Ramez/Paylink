"""SQLAlchemy models of payment_processing (er.puml, M2): payment and its state history.

payer_id, agent_id, service_id and fee_rule_id are plain columns: no foreign keys into other
modules (api-conventions). biller_code is kept on the payment so Reconciliation can ask for a
biller's payments of a day without reading the catalog. [Guess] er.puml does not list it.
"""
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

STATES_SQL = ("'Initiated', 'FundsHeld', 'SentToBiller', 'Unknown', 'Completed', 'Failed', "
              "'Rejected', 'Refunded'")
# Every legal row of payment_state_history (the State pattern in domain/states.py, as SQL).
TRANSITIONS_SQL = (
    "(from_state IS NULL AND to_state = 'Initiated') OR "
    "(from_state = 'Initiated' AND to_state IN ('FundsHeld', 'Rejected')) OR "
    "(from_state = 'FundsHeld' AND to_state = 'SentToBiller') OR "
    "(from_state = 'SentToBiller' AND to_state IN ('Unknown', 'Failed', 'Completed')) OR "
    "(from_state = 'Unknown' AND to_state IN ('Failed', 'Completed')) OR "
    "(from_state = 'Failed' AND to_state = 'Refunded')"
)
MONEY = Numeric(19, 2)


class Base(DeclarativeBase):
    pass


class PaymentRow(Base):
    __tablename__ = "payment"
    __table_args__ = (
        UniqueConstraint("reference", name="payment_reference_key"),
        UniqueConstraint("initiator_id", "idempotency_key",
                         name="payment_initiator_idempotency_key"),
        CheckConstraint(f"state IN ({STATES_SQL})", name="payment_state_ck"),
        CheckConstraint("bill_amount > 0 AND fee_amount >= 0", name="payment_amounts_ck"),
        CheckConstraint("total_amount = bill_amount + fee_amount", name="payment_total_ck"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    reference: Mapped[str] = mapped_column(String(40))
    initiator_id: Mapped[UUID] = mapped_column(Uuid)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))
    payer_id: Mapped[UUID] = mapped_column(Uuid)
    agent_id: Mapped[UUID | None] = mapped_column(Uuid)
    service_id: Mapped[UUID] = mapped_column(Uuid)
    biller_code: Mapped[str] = mapped_column(String(50))
    input_values: Mapped[dict] = mapped_column(JSONB)
    bill_amount: Mapped[Decimal] = mapped_column(MONEY)
    fee_amount: Mapped[Decimal] = mapped_column(MONEY)
    total_amount: Mapped[Decimal] = mapped_column(MONEY)
    fee_rule_id: Mapped[UUID] = mapped_column(Uuid)
    fee_rule_version: Mapped[int] = mapped_column(Integer)
    promotion_id: Mapped[UUID | None] = mapped_column(Uuid)
    state: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaymentStateHistoryRow(Base):
    __tablename__ = "payment_state_history"
    __table_args__ = (
        CheckConstraint(TRANSITIONS_SQL, name="payment_state_history_transition_ck"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    payment_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payment.id"), index=True)
    from_state: Mapped[str | None] = mapped_column(String(20))
    to_state: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaymentRequeryRow(Base):
    """One re-query command of an Unknown payment (attempt 1..3, US-12). Statuses: PENDING,
    RUNNING (claimed by a runner), ANSWERED, NO_ANSWER, CANCELLED (finished another way)."""

    __tablename__ = "payment_requery"
    __table_args__ = (
        UniqueConstraint("payment_id", "attempt", name="payment_requery_attempt_key"),
        CheckConstraint("attempt BETWEEN 1 AND 10", name="payment_requery_attempt_ck"),
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'ANSWERED', 'NO_ANSWER', 'CANCELLED')",
            name="payment_requery_status_ck"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    payment_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payment.id"))
    attempt: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(10))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
