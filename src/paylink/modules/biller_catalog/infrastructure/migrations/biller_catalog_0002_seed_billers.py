"""Seed the three live billers of the brief (ElectroCo, AquaCo, TopUpNet), one service each.

Ids are frozen copies of paylink.modules.biller_catalog.domain.seed.

Revision ID: biller_catalog_0002
Revises: biller_catalog_0001
Create Date: 2026-12-16
"""
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from alembic import op

revision: str = "biller_catalog_0002"
down_revision: str | Sequence[str] | None = "biller_catalog_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BILLERS = [
    ("b0000000-0000-4000-8000-000000000001", "ELECTROCO", "ElectroCo"),
    ("b0000000-0000-4000-8000-000000000002", "AQUACO", "AquaCo"),
    ("b0000000-0000-4000-8000-000000000003", "TOPUPNET", "TopUpNet"),
]
# id, biller_id, code, name, category, min, max
SERVICES = [
    ("5e000000-0000-4000-8000-000000000001", BILLERS[0][0], "ELECTRICITY_BILL",
     "Electricity bill", "ELECTRICITY", "5.00", "10000.00"),
    ("5e000000-0000-4000-8000-000000000002", BILLERS[1][0], "WATER_BILL",
     "Water bill", "WATER", "5.00", "10000.00"),
    ("5e000000-0000-4000-8000-000000000003", BILLERS[2][0], "MOBILE_TOPUP",
     "Mobile top-up", "MOBILE", "5.00", "1000.00"),
]
# id, service_id, name, label, pattern
FIELDS = [
    ("f1000000-0000-4000-8000-000000000001", SERVICES[0][0], "meter_number",
     "Meter number", "[0-9]{8,12}"),
    ("f1000000-0000-4000-8000-000000000002", SERVICES[1][0], "account_number",
     "Water account number", "AQ[0-9]{6,10}"),
    ("f1000000-0000-4000-8000-000000000003", SERVICES[2][0], "phone_number",
     "Mobile number", "01[0125][0-9]{8}"),
]


biller = sa.table(
    "biller", sa.column("id", sa.Uuid), sa.column("code"), sa.column("name"),
    sa.column("active", sa.Boolean), sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("updated_at", sa.DateTime(timezone=True)),
)
service = sa.table(
    "service", sa.column("id", sa.Uuid), sa.column("biller_id", sa.Uuid), sa.column("code"),
    sa.column("name"), sa.column("category"), sa.column("min_amount", sa.Numeric(19, 2)),
    sa.column("max_amount", sa.Numeric(19, 2)), sa.column("active", sa.Boolean),
)
field = sa.table(
    "service_input_field", sa.column("id", sa.Uuid), sa.column("service_id", sa.Uuid),
    sa.column("name"), sa.column("label"), sa.column("pattern"),
    sa.column("required", sa.Boolean), sa.column("position", sa.Integer),
)


def upgrade() -> None:
    now = datetime.now(UTC)
    op.bulk_insert(biller, [
        {"id": UUID(i), "code": c, "name": n, "active": True, "created_at": now,
         "updated_at": now}
        for i, c, n in BILLERS
    ])
    op.bulk_insert(service, [
        {"id": UUID(i), "biller_id": UUID(b), "code": c, "name": n, "category": cat,
         "min_amount": Decimal(lo), "max_amount": Decimal(hi), "active": True}
        for i, b, c, n, cat, lo, hi in SERVICES
    ])
    op.bulk_insert(field, [
        {"id": UUID(i), "service_id": UUID(s), "name": n, "label": label, "pattern": p,
         "required": True, "position": 0}
        for i, s, n, label, p in FIELDS
    ])


def downgrade() -> None:
    op.execute(field.delete().where(field.c.service_id.in_([UUID(s[0]) for s in SERVICES])))
    op.execute(service.delete().where(service.c.id.in_([UUID(s[0]) for s in SERVICES])))
    op.execute(biller.delete().where(biller.c.id.in_([UUID(b[0]) for b in BILLERS])))
