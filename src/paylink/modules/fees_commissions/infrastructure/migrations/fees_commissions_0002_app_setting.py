"""app_setting: the section 2.6 business rules, editable by admins without a redeploy (FR-24).

Seeded with frozen copies of BusinessRules' defaults (a migration never imports app code).

Revision ID: fees_commissions_0002
Revises: fees_commissions_0001
Create Date: 2026-12-16
"""
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "fees_commissions_0002"
down_revision: str | Sequence[str] | None = "fees_commissions_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEED = {
    "daily_limit_basic": "5000.00", "daily_limit_verified": "30000.00",
    "min_payment": "5.00", "max_payment": "10000.00", "commission_rate": "0.40",
    "velocity_max_payments": 5, "velocity_window_seconds": 60, "velocity_block_minutes": 10,
    "biller_timeout_seconds": 10, "requery_delays_minutes": [1, 5, 15],
    "notification_retries": 3,
}


def upgrade() -> None:
    table = op.create_table(
        "app_setting",
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("value", JSONB, nullable=False),
        sa.Column("updated_by_staff_id", sa.Uuid),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)
    op.bulk_insert(table, [{"key": k, "value": v, "updated_at": now} for k, v in SEED.items()])


def downgrade() -> None:
    op.drop_table("app_setting")
