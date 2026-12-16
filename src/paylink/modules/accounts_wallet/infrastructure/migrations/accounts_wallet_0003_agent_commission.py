"""agent_commission (FR-17): one row per agent payment, PAID with its COMMISSION transaction.

payment_reference is text instead of a foreign key to payment: that table belongs to Payment
Processing (M2), and modules share no foreign keys (api-conventions).

Revision ID: accounts_wallet_0003
Revises: accounts_wallet_0002
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "accounts_wallet_0003"
down_revision: str | Sequence[str] | None = "accounts_wallet_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "agent_commission",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("agent_id", sa.Uuid, sa.ForeignKey("app_user.id"), nullable=False),
        sa.Column("payment_reference", sa.String(150), nullable=False),
        sa.Column("amount", sa.Numeric(19, 2), nullable=False),
        sa.Column("rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("ledger_transaction_id", sa.Uuid, sa.ForeignKey("ledger_transaction.id")),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("paid_at", TZ),
        sa.UniqueConstraint("payment_reference", name="agent_commission_payment_reference_key"),
        sa.UniqueConstraint("ledger_transaction_id",
                            name="agent_commission_ledger_transaction_id_key"),
        sa.CheckConstraint("amount > 0", name="agent_commission_amount_ck"),
        sa.CheckConstraint("rate > 0 AND rate <= 1", name="agent_commission_rate_ck"),
        sa.CheckConstraint("status IN ('PENDING', 'PAID', 'CANCELLED')",
                           name="agent_commission_status_ck"),
        sa.CheckConstraint(
            "status <> 'PAID' OR (ledger_transaction_id IS NOT NULL AND paid_at IS NOT NULL)",
            name="agent_commission_paid_ck",
        ),
    )


def downgrade() -> None:
    op.drop_table("agent_commission")
