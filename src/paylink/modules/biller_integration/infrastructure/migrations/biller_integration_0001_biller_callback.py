"""biller_callback: the first callback per biller and reference; duplicates are counted.

Revision ID: biller_integration_0001
Revises: biller_integration_0000
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "biller_integration_0001"
down_revision: str | Sequence[str] | None = "biller_integration_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "biller_callback",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("biller_code", sa.String(50), nullable=False),
        sa.Column("reference", sa.String(100), nullable=False),
        sa.Column("outcome", sa.String(10), nullable=False),
        sa.Column("code", sa.String(50)),
        sa.Column("reason", sa.String(300)),
        sa.Column("biller_reference", sa.String(100)),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("received_at", TZ, nullable=False),
        sa.Column("duplicate_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_duplicate_at", TZ),
        sa.UniqueConstraint("biller_code", "reference",
                            name="biller_callback_biller_reference_key"),
        sa.CheckConstraint("outcome IN ('PAID', 'REFUSED')", name="biller_callback_outcome_ck"),
        sa.CheckConstraint("duplicate_count >= 0", name="biller_callback_duplicates_ck"),
    )


def downgrade() -> None:
    op.drop_table("biller_callback")
