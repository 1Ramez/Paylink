"""Record exact amount mismatches in reconciliation reports.

Revision ID: reconciliation_0002
Revises: reconciliation_0001
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "reconciliation_0002"
down_revision: str | Sequence[str] | None = "reconciliation_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_OLD_TYPES = "('LISTED_BUT_FAILED', 'COMPLETED_NOT_LISTED', 'UNKNOWN_REFERENCE')"
_NEW_TYPES = (
    "('LISTED_BUT_FAILED', 'COMPLETED_NOT_LISTED', 'UNKNOWN_REFERENCE', 'AMOUNT_MISMATCH')"
)


def upgrade() -> None:
    op.add_column(
        "reconciliation_difference",
        sa.Column("paylink_amount", sa.Numeric(precision=19, scale=2), nullable=True),
    )
    op.drop_constraint(
        "ck_reconciliation_difference_type",
        "reconciliation_difference",
        type_="check",
    )
    op.create_check_constraint(
        "ck_reconciliation_difference_type",
        "reconciliation_difference",
        f"difference_type IN {_NEW_TYPES}",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_reconciliation_difference_type",
        "reconciliation_difference",
        type_="check",
    )
    op.create_check_constraint(
        "ck_reconciliation_difference_type",
        "reconciliation_difference",
        f"difference_type IN {_OLD_TYPES}",
    )
    op.drop_column("reconciliation_difference", "paylink_amount")
