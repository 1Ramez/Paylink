"""payment_requery: re-query commands for Unknown payments (US-12, Command pattern).

Revision ID: payment_processing_0002
Revises: payment_processing_0001
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "payment_processing_0002"
down_revision: str | Sequence[str] | None = "payment_processing_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "payment_requery",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("payment_id", sa.Uuid, sa.ForeignKey("payment.id"), nullable=False),
        sa.Column("attempt", sa.Integer, nullable=False),
        sa.Column("due_at", TZ, nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("executed_at", TZ),
        sa.UniqueConstraint("payment_id", "attempt", name="payment_requery_attempt_key"),
        sa.CheckConstraint("attempt BETWEEN 1 AND 10", name="payment_requery_attempt_ck"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'ANSWERED', 'NO_ANSWER', 'CANCELLED')",
            name="payment_requery_status_ck"),
    )
    op.create_index("ix_payment_requery_due_at", "payment_requery", ["due_at"])


def downgrade() -> None:
    op.drop_table("payment_requery")
