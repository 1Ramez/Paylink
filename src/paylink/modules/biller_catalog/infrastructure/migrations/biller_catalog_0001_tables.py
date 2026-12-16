"""Create biller and service tables.

Revision ID: biller_catalog_0001
Revises: biller_catalog_0000
Create Date: 2026-12-16
"""
from collections.abc import Sequence
from decimal import Decimal

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

from paylink.modules.biller_catalog.domain.seed_ids import (
    AQUACO_BILLER_ID,
    AQUACO_CODE,
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_BILLER_ID,
    ELECTROCO_CODE,
    ELECTROCO_ELECTRICITY_SERVICE_ID,
    NETCO_BILLER_ID,
    NETCO_CODE,
    NETCO_INTERNET_SERVICE_ID,
    TOPUPNET_BILLER_ID,
    TOPUPNET_CODE,
    TOPUPNET_MOBILE_SERVICE_ID,
)

revision: str = "biller_catalog_0001"
down_revision: str | Sequence[str] | None = "biller_catalog_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Create biller table
    op.create_table(
        "biller",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(50), unique=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("active", sa.Boolean, default=True, nullable=False),
    )

    # Create service table
    op.create_table(
        "service",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "biller_id",
            UUID(as_uuid=True),
            sa.ForeignKey("biller.id"),
            nullable=False,
        ),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("min_amount", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("max_amount", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("input_fields", JSONB, default=list, nullable=False),
        sa.Column("active", sa.Boolean, default=True, nullable=False),
    )

    # Create index on biller_id
    op.create_index("ix_service_biller_id", "service", ["biller_id"])

    # Seed billers
    op.execute(
        f"""
        INSERT INTO biller (id, code, name, active) VALUES
        ('{ELECTROCO_BILLER_ID}', '{ELECTROCO_CODE}', 'ElectroCo Electricity', true),
        ('{AQUACO_BILLER_ID}', '{AQUACO_CODE}', 'AquaCo Water Services', true),
        ('{TOPUPNET_BILLER_ID}', '{TOPUPNET_CODE}', 'TopUpNet Mobile', true),
        ('{NETCO_BILLER_ID}', '{NETCO_CODE}', 'NetCo Internet', true)
        """
    )

    # Seed services
    electricity_fields = (
        '[{"name": "meter_number", "label": "Meter Number", '
        '"pattern": "^[0-9]{10}$", "required": true}]'
    )
    water_fields = (
        '[{"name": "account_number", "label": "Account Number", '
        '"pattern": "^[A-Z]{2}[0-9]{8}$", "required": true}]'
    )
    mobile_fields = (
        '[{"name": "phone_number", "label": "Phone Number", '
        '"pattern": "^01[0-9]{9}$", "required": true}]'
    )
    internet_fields = (
        '[{"name": "subscription_id", "label": "Subscription ID", '
        '"pattern": "^NET[0-9]{7}$", "required": true}]'
    )

    op.execute(
        f"""
        INSERT INTO service (id, biller_id, code, name, category, min_amount, max_amount, input_fields, active) VALUES
        ('{ELECTROCO_ELECTRICITY_SERVICE_ID}', '{ELECTROCO_BILLER_ID}', 'ELEC_BILL', 'Electricity Bill Payment', 'ELECTRICITY', 5.00, 10000.00, '{electricity_fields}', true),
        ('{AQUACO_WATER_SERVICE_ID}', '{AQUACO_BILLER_ID}', 'WATER_BILL', 'Water Bill Payment', 'WATER', 5.00, 10000.00, '{water_fields}', true),
        ('{TOPUPNET_MOBILE_SERVICE_ID}', '{TOPUPNET_BILLER_ID}', 'MOBILE_TOPUP', 'Mobile Top-up', 'MOBILE', 5.00, 10000.00, '{mobile_fields}', true),
        ('{NETCO_INTERNET_SERVICE_ID}', '{NETCO_BILLER_ID}', 'INTERNET_BILL', 'Internet Bill Payment', 'INTERNET', 5.00, 10000.00, '{internet_fields}', true)
        """
    )


def downgrade() -> None:
    op.drop_index("ix_service_biller_id")
    op.drop_table("service")
    op.drop_table("biller")
