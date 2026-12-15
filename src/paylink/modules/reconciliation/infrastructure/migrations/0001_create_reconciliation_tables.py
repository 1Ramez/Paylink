"""Create the settlement and reconciliation tables.

Revision ID: reconciliation_0001
Revises: reconciliation_0000
Create Date: 2026-12-12
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "reconciliation_0001"
down_revision: str | Sequence[str] | None = "reconciliation_0000"
branch_labels: str | Sequence[str] | None = None
# TODO: depend on M2's payment and M3's biller table revisions before applying this migration.
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "settlement_file",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("biller_id", sa.Uuid(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column(
            "received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_settlement_file"),
        sa.ForeignKeyConstraint(["biller_id"], ["biller.id"], name="fk_settlement_file_biller_id"),
        sa.UniqueConstraint("biller_id", "business_date", name="uq_settlement_file_biller_date"),
    )
    op.create_table(
        "settlement_entry",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("settlement_file_id", sa.Uuid(), nullable=False),
        sa.Column("payment_reference", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=2), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_settlement_entry"),
        sa.ForeignKeyConstraint(
            ["settlement_file_id"],
            ["settlement_file.id"],
            name="fk_settlement_entry_settlement_file_id",
        ),
        sa.UniqueConstraint(
            "settlement_file_id", "payment_reference", name="uq_settlement_entry_file_reference"
        ),
    )
    op.create_table(
        "reconciliation_report",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("settlement_file_id", sa.Uuid(), nullable=False),
        sa.Column(
            "generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_report"),
        sa.ForeignKeyConstraint(
            ["settlement_file_id"],
            ["settlement_file.id"],
            name="fk_reconciliation_report_settlement_file_id",
        ),
        sa.UniqueConstraint("settlement_file_id", name="uq_reconciliation_report_settlement_file"),
    )
    op.create_table(
        "reconciliation_difference",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=True),
        sa.Column("settlement_entry_id", sa.Uuid(), nullable=True),
        sa.Column("difference_type", sa.String(length=30), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_difference"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reconciliation_report.id"],
            name="fk_reconciliation_difference_report_id",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payment.id"], name="fk_reconciliation_difference_payment_id"
        ),
        sa.ForeignKeyConstraint(
            ["settlement_entry_id"],
            ["settlement_entry.id"],
            name="fk_reconciliation_difference_entry_id",
        ),
        sa.CheckConstraint(
            "difference_type IN ('LISTED_BUT_FAILED', 'COMPLETED_NOT_LISTED', 'UNKNOWN_REFERENCE')",
            name="ck_reconciliation_difference_type",
        ),
        sa.CheckConstraint(
            "payment_id IS NOT NULL OR settlement_entry_id IS NOT NULL",
            name="ck_reconciliation_difference_has_target",
        ),
    )


def downgrade() -> None:
    op.drop_table("reconciliation_difference")
    op.drop_table("reconciliation_report")
    op.drop_table("settlement_entry")
    op.drop_table("settlement_file")
