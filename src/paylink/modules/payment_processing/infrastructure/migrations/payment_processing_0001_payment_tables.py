"""payment and payment_state_history (er.puml, M2).

No foreign keys into other modules (api-conventions). The history CHECK lists every legal
transition, so even a hand-written row cannot record, say, Completed -> Refunded.

Revision ID: payment_processing_0001
Revises: payment_processing_0000
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "payment_processing_0001"
down_revision: str | Sequence[str] | None = "payment_processing_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
MONEY = sa.Numeric(19, 2)
# Frozen copies of infrastructure/models.py (a migration never imports app code).
STATES_SQL = ("'Initiated', 'FundsHeld', 'SentToBiller', 'Unknown', 'Completed', 'Failed', "
              "'Rejected', 'Refunded'")
TRANSITIONS_SQL = (
    "(from_state IS NULL AND to_state = 'Initiated') OR "
    "(from_state = 'Initiated' AND to_state IN ('FundsHeld', 'Rejected')) OR "
    "(from_state = 'FundsHeld' AND to_state = 'SentToBiller') OR "
    "(from_state = 'SentToBiller' AND to_state IN ('Unknown', 'Failed', 'Completed')) OR "
    "(from_state = 'Unknown' AND to_state IN ('Failed', 'Completed')) OR "
    "(from_state = 'Failed' AND to_state = 'Refunded')"
)


def upgrade() -> None:
    op.create_table(
        "payment",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False),
        sa.Column("initiator_id", sa.Uuid, nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("payer_id", sa.Uuid, nullable=False),
        sa.Column("agent_id", sa.Uuid),
        sa.Column("service_id", sa.Uuid, nullable=False),
        sa.Column("biller_code", sa.String(50), nullable=False),
        sa.Column("input_values", JSONB, nullable=False),
        sa.Column("bill_amount", MONEY, nullable=False),
        sa.Column("fee_amount", MONEY, nullable=False),
        sa.Column("total_amount", MONEY, nullable=False),
        sa.Column("fee_rule_id", sa.Uuid, nullable=False),
        sa.Column("fee_rule_version", sa.Integer, nullable=False),
        sa.Column("promotion_id", sa.Uuid),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("updated_at", TZ, nullable=False),
        sa.UniqueConstraint("reference", name="payment_reference_key"),
        sa.UniqueConstraint("initiator_id", "idempotency_key",
                            name="payment_initiator_idempotency_key"),
        sa.CheckConstraint(f"state IN ({STATES_SQL})", name="payment_state_ck"),
        sa.CheckConstraint("bill_amount > 0 AND fee_amount >= 0", name="payment_amounts_ck"),
        sa.CheckConstraint("total_amount = bill_amount + fee_amount", name="payment_total_ck"),
    )
    op.create_table(
        "payment_state_history",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("payment_id", sa.Uuid, sa.ForeignKey("payment.id"), nullable=False),
        sa.Column("from_state", sa.String(20)),
        sa.Column("to_state", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("occurred_at", TZ, nullable=False),
        sa.CheckConstraint(TRANSITIONS_SQL, name="payment_state_history_transition_ck"),
    )
    op.create_index("ix_payment_state_history_payment_id", "payment_state_history",
                    ["payment_id"])


def downgrade() -> None:
    op.drop_table("payment_state_history")
    op.drop_table("payment")
