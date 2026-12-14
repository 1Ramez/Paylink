"""Accounts: app_user, staff_account, wallet, append-only audit_log; seed demo staff.

Revision ID: accounts_wallet_0001
Revises: accounts_wallet_0000
Create Date: 2026-12-14
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "accounts_wallet_0001"
down_revision: str | Sequence[str] | None = "accounts_wallet_0000"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same ids as paylink.modules.accounts_wallet.domain.staff (frozen here on purpose).
SEED_ADMIN_ID = "11111111-1111-4111-8111-111111111111"
SEED_SUPPORT_ID = "22222222-2222-4222-8222-222222222222"

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("user_type", sa.String(10), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("blocked_until", TZ),
        sa.Column("verification_level", sa.String(10)),
        sa.Column("terminal_id", sa.String(50)),
        sa.Column("push_token", sa.String(255)),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("phone", name="app_user_phone_key"),
        sa.UniqueConstraint("terminal_id", name="app_user_terminal_id_key"),
        sa.CheckConstraint("user_type IN ('CUSTOMER', 'AGENT')", name="app_user_type_ck"),
        sa.CheckConstraint("status IN ('ACTIVE', 'BLOCKED')", name="app_user_status_ck"),
        sa.CheckConstraint(
            "(user_type = 'CUSTOMER' AND verification_level IN ('BASIC', 'VERIFIED')"
            " AND terminal_id IS NULL)"
            " OR (user_type = 'AGENT' AND verification_level IS NULL AND terminal_id IS NOT NULL)",
            name="app_user_customer_agent_columns_ck",
        ),
    )
    op.create_table(
        "staff_account",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("email", name="staff_account_email_key"),
        sa.CheckConstraint("role IN ('ADMIN', 'SUPPORT')", name="staff_account_role_ck"),
    )
    op.create_table(
        "wallet",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("user_id", sa.Uuid, sa.ForeignKey("app_user.id"), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("user_id", name="wallet_user_id_key"),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("action_type", sa.String(20), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("actor_type", sa.String(10), nullable=False),
        sa.Column("actor_user_id", sa.Uuid, sa.ForeignKey("app_user.id")),
        sa.Column("actor_staff_id", sa.Uuid, sa.ForeignKey("staff_account.id")),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.Uuid, nullable=False),
        sa.Column("occurred_at", TZ, nullable=False),
        sa.CheckConstraint(
            "action_type IN ('FINANCIAL_MOVEMENT', 'ADMINISTRATIVE')", name="audit_log_type_ck"
        ),
        sa.CheckConstraint("length(btrim(reason)) > 0", name="audit_log_reason_ck"),
        sa.CheckConstraint(
            "(actor_type IN ('CUSTOMER', 'AGENT') AND actor_user_id IS NOT NULL"
            " AND actor_staff_id IS NULL)"
            " OR (actor_type = 'STAFF' AND actor_staff_id IS NOT NULL AND actor_user_id IS NULL)"
            " OR (actor_type = 'SYSTEM' AND actor_user_id IS NULL AND actor_staff_id IS NULL)",
            name="audit_log_actor_shape_ck",
        ),
    )
    op.create_index("audit_log_resource_idx", "audit_log", ["resource_type", "resource_id"])
    # Shared by every append-only table of this module (ledger tables reuse it).
    op.execute(
        """
        CREATE FUNCTION accounts_wallet_reject_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log"
        " FOR EACH ROW EXECUTE FUNCTION accounts_wallet_reject_change()"
    )
    op.execute(
        f"""
        INSERT INTO staff_account (id, email, display_name, role, active, created_at) VALUES
            ('{SEED_ADMIN_ID}', 'admin@paylink.test', 'Demo Admin', 'ADMIN', true, now()),
            ('{SEED_SUPPORT_ID}', 'support@paylink.test', 'Demo Support', 'SUPPORT', true, now())
        """
    )


def downgrade() -> None:
    op.drop_table("audit_log")
    op.execute("DROP FUNCTION accounts_wallet_reject_change()")
    op.drop_table("wallet")
    op.drop_table("staff_account")
    op.drop_table("app_user")
