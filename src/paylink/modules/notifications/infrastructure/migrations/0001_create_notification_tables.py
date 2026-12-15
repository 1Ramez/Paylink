"""Create the notification and notification_attempt tables.

Revision ID: notifications_0001
Revises: notifications_0000
Create Date: 2026-12-12
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "notifications_0001"
down_revision: str | Sequence[str] | None = "notifications_0000"
branch_labels: str | Sequence[str] | None = None
# TODO: add a dependency on M2's payment-table revision before applying this migration.
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=10), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("template_code", sa.String(length=50), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=15), server_default="PENDING", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notification"),
        sa.ForeignKeyConstraint(["payment_id"], ["payment.id"], name="fk_notification_payment_id"),
        sa.UniqueConstraint(
            "payment_id", "channel", "event_type", name="uq_notification_payment_channel_event"
        ),
        sa.CheckConstraint("channel IN ('SMS', 'PUSH', 'EMAIL')", name="ck_notification_channel"),
        sa.CheckConstraint(
            "event_type IN ('PAYMENT_COMPLETED', 'PAYMENT_FAILED')",
            name="ck_notification_event_type",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'SENT', 'UNDELIVERED')", name="ck_notification_status"
        ),
        sa.CheckConstraint("attempt_count BETWEEN 0 AND 4", name="ck_notification_attempt_count"),
    )
    op.create_table(
        "notification_attempt",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("notification_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=10), nullable=False),
        sa.Column("provider_error", sa.Text(), nullable=True),
        sa.Column(
            "attempted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notification_attempt"),
        sa.ForeignKeyConstraint(
            ["notification_id"], ["notification.id"], name="fk_notification_attempt_notification_id"
        ),
        sa.UniqueConstraint(
            "notification_id", "attempt_number", name="uq_notification_attempt_number"
        ),
        sa.CheckConstraint(
            "attempt_number BETWEEN 1 AND 4", name="ck_notification_attempt_attempt_number"
        ),
        sa.CheckConstraint("outcome IN ('SENT', 'FAILED')", name="ck_notification_attempt_outcome"),
    )


def downgrade() -> None:
    op.drop_table("notification_attempt")
    op.drop_table("notification")
