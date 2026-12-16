"""fee_rule (versioned, append-only) and promotion; seed one rule per seeded catalog service.

service_id and biller_code are plain columns (no FK into biller_catalog, api-conventions).
Seeded service ids are frozen copies of biller_catalog.domain.seed.

Revision ID: fees_commissions_0001
Revises: fees_commissions_0000
Create Date: 2026-12-16
"""
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "fees_commissions_0001"
down_revision: str | Sequence[str] | None = "fees_commissions_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
EPOCH = datetime(2026, 1, 1, tzinfo=UTC)
# rule id, service id, strategy, parameters (brief section 2.6)
SEED_RULES = [
    ("fee00000-0000-4000-8000-000000000001", "5e000000-0000-4000-8000-000000000001",
     "FIXED", {"amount": "2.50"}),
    ("fee00000-0000-4000-8000-000000000002", "5e000000-0000-4000-8000-000000000002",
     "FIXED", {"amount": "2.50"}),
    ("fee00000-0000-4000-8000-000000000003", "5e000000-0000-4000-8000-000000000003",
     "PERCENTAGE", {"rate": "0.015", "minimum": "1.00"}),
]


def upgrade() -> None:
    fee_rule = op.create_table(
        "fee_rule",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("service_id", sa.Uuid, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("strategy_type", sa.String(20), nullable=False),
        sa.Column("parameters", JSONB, nullable=False),
        sa.Column("effective_from", TZ, nullable=False),
        sa.Column("created_by_staff_id", sa.Uuid),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("service_id", "version", name="fee_rule_service_version_key"),
        sa.UniqueConstraint("id", "version", name="fee_rule_id_version_key"),
        sa.CheckConstraint("strategy_type IN ('FIXED', 'PERCENTAGE', 'TIERED')",
                           name="fee_rule_strategy_ck"),
    )
    op.execute(
        """
        CREATE FUNCTION fees_commissions_reject_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER fee_rule_append_only BEFORE UPDATE OR DELETE ON fee_rule"
        " FOR EACH ROW EXECUTE FUNCTION fees_commissions_reject_change()"
    )
    op.create_table(
        "promotion",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("biller_code", sa.String(50), nullable=False),
        sa.Column("start_at", TZ, nullable=False),
        sa.Column("end_at", TZ, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("created_by_staff_id", sa.Uuid),
        sa.Column("created_at", TZ, nullable=False),
        sa.CheckConstraint("end_at > start_at", name="promotion_window_ck"),
    )
    op.bulk_insert(fee_rule, [
        {"id": UUID(rule_id), "service_id": UUID(service_id), "version": 1,
         "strategy_type": strategy, "parameters": parameters, "effective_from": EPOCH,
         "created_by_staff_id": None, "created_at": EPOCH}
        for rule_id, service_id, strategy, parameters in SEED_RULES
    ])


def downgrade() -> None:
    op.drop_table("promotion")
    op.drop_table("fee_rule")
    op.execute("DROP FUNCTION fees_commissions_reject_change()")
