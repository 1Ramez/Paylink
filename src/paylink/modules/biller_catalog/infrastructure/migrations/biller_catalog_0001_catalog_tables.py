"""Catalog tables: biller, service, service_input_field.

Revision ID: biller_catalog_0001
Revises: biller_catalog_0000
Create Date: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "biller_catalog_0001"
down_revision: str | Sequence[str] | None = "biller_catalog_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
MONEY = sa.Numeric(19, 2)


def upgrade() -> None:
    op.create_table(
        "biller",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("updated_at", TZ, nullable=False),
        sa.UniqueConstraint("code", name="biller_code_key"),
    )
    op.create_table(
        "service",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("biller_id", sa.Uuid, nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("min_amount", MONEY, nullable=False),
        sa.Column("max_amount", MONEY, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.ForeignKeyConstraint(["biller_id"], ["biller.id"], name="service_biller_id_fkey"),
        sa.UniqueConstraint("biller_id", "code", name="service_biller_code_key"),
        sa.CheckConstraint(
            "min_amount > 0 AND min_amount <= max_amount", name="service_amounts_ck"
        ),
        sa.CheckConstraint(
            "category IN ('ELECTRICITY', 'WATER', 'MOBILE', 'INTERNET')", name="service_category_ck"
        ),
    )
    op.create_table(
        "service_input_field",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("service_id", sa.Uuid, nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("pattern", sa.String(200)),
        sa.Column("required", sa.Boolean, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(
            ["service_id"], ["service.id"], name="service_input_field_service_id_fkey"
        ),
        sa.UniqueConstraint("service_id", "name", name="service_input_field_service_name_key"),
    )


def downgrade() -> None:
    op.drop_table("service_input_field")
    op.drop_table("service")
    op.drop_table("biller")
