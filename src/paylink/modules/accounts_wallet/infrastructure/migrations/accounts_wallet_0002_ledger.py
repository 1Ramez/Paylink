"""Double-entry ledger: ledger_account, ledger_transaction, ledger_entry, audit_log_ledger_link.

Deferred constraint triggers check at COMMIT that every ledger transaction is balanced
(debits = credits, at least one entry) and has an audit link (NFR-01, NFR-02). The ledger
tables are append-only.

Revision ID: accounts_wallet_0002
Revises: accounts_wallet_0001
Create Date: 2026-12-14
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "accounts_wallet_0002"
down_revision: str | Sequence[str] | None = "accounts_wallet_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
# Same ids as infrastructure/ledger.py SYSTEM_ACCOUNT_IDS (frozen here on purpose).
FEE_INCOME_ID = "00000000-0000-4000-8000-00000000fee1"
TOPUP_CLEARING_ID = "00000000-0000-4000-8000-0000000070c1"


def upgrade() -> None:
    op.create_table(
        "ledger_account",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("account_type", sa.String(20), nullable=False),
        sa.Column("normal_side", sa.String(6), nullable=False),
        sa.Column("wallet_id", sa.Uuid, sa.ForeignKey("wallet.id")),
        # Plain text, no FK to biller_catalog: modules do not share foreign keys.
        sa.Column("biller_code", sa.String(50)),
        sa.UniqueConstraint("code", name="ledger_account_code_key"),
        sa.CheckConstraint(
            "account_type IN ('WALLET_AVAILABLE', 'WALLET_HELD', 'BILLER_PAYABLE',"
            " 'FEE_INCOME', 'TOPUP_CLEARING')",
            name="ledger_account_type_ck",
        ),
        sa.CheckConstraint("normal_side IN ('DEBIT', 'CREDIT')", name="ledger_account_side_ck"),
        sa.CheckConstraint(
            "(account_type IN ('WALLET_AVAILABLE', 'WALLET_HELD')"
            " AND wallet_id IS NOT NULL AND biller_code IS NULL)"
            " OR (account_type = 'BILLER_PAYABLE' AND biller_code IS NOT NULL"
            " AND wallet_id IS NULL)"
            " OR (account_type IN ('FEE_INCOME', 'TOPUP_CLEARING')"
            " AND wallet_id IS NULL AND biller_code IS NULL)",
            name="ledger_account_owner_ck",
        ),
    )
    op.create_index(
        "ledger_account_wallet_type_key", "ledger_account", ["wallet_id", "account_type"],
        unique=True, postgresql_where=sa.text("wallet_id IS NOT NULL"),
    )
    op.create_index(
        "ledger_account_biller_type_key", "ledger_account", ["biller_code", "account_type"],
        unique=True, postgresql_where=sa.text("biller_code IS NOT NULL"),
    )
    op.create_table(
        "ledger_transaction",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("type", sa.String(12), nullable=False),
        sa.Column("reference", sa.String(150), nullable=False),
        sa.Column("description", sa.String(255), nullable=False),
        sa.Column("biller_code", sa.String(50)),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("posted_at", TZ, nullable=False),
        sa.UniqueConstraint("type", "reference", name="ledger_transaction_type_ref_key"),
        sa.CheckConstraint(
            "type IN ('TOPUP', 'HOLD', 'CAPTURE', 'FEE', 'RELEASE', 'COMMISSION', 'REVERSAL')",
            name="ledger_transaction_type_ck",
        ),
    )
    op.create_table(
        "ledger_entry",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "transaction_id", sa.Uuid, sa.ForeignKey("ledger_transaction.id"), nullable=False
        ),
        sa.Column("account_id", sa.Uuid, sa.ForeignKey("ledger_account.id"), nullable=False),
        sa.Column("direction", sa.String(6), nullable=False),
        sa.Column("amount", sa.Numeric(19, 2), nullable=False),
        sa.CheckConstraint("direction IN ('DEBIT', 'CREDIT')", name="ledger_entry_direction_ck"),
        sa.CheckConstraint("amount > 0", name="ledger_entry_amount_ck"),
    )
    op.create_index("ledger_entry_transaction_idx", "ledger_entry", ["transaction_id"])
    op.create_index("ledger_entry_account_idx", "ledger_entry", ["account_id"])
    op.create_table(
        "audit_log_ledger_link",
        sa.Column("audit_id", sa.BigInteger, sa.ForeignKey("audit_log.id"), primary_key=True),
        sa.Column(
            "ledger_transaction_id", sa.Uuid, sa.ForeignKey("ledger_transaction.id"),
            primary_key=True,
        ),
    )

    op.execute(
        """
        CREATE FUNCTION ledger_check_transaction() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            txn uuid;
            entries int;
            debits numeric;
            credits numeric;
        BEGIN
            IF TG_TABLE_NAME = 'ledger_entry' THEN
                txn := NEW.transaction_id;
            ELSE
                txn := NEW.id;
            END IF;
            SELECT count(*),
                   coalesce(sum(amount) FILTER (WHERE direction = 'DEBIT'), 0),
                   coalesce(sum(amount) FILTER (WHERE direction = 'CREDIT'), 0)
              INTO entries, debits, credits
              FROM ledger_entry WHERE transaction_id = txn;
            IF entries = 0 OR debits <> credits THEN
                RAISE EXCEPTION 'ledger transaction % is unbalanced (debits %, credits %)',
                    txn, debits, credits USING ERRCODE = 'check_violation';
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM audit_log_ledger_link WHERE ledger_transaction_id = txn
            ) THEN
                RAISE EXCEPTION 'ledger transaction % has no audit record', txn
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NULL;
        END;
        $$
        """
    )
    for table in ("ledger_transaction", "ledger_entry"):
        op.execute(
            f"CREATE CONSTRAINT TRIGGER {table}_balanced_and_audited AFTER INSERT ON {table}"
            " DEFERRABLE INITIALLY DEFERRED FOR EACH ROW"
            " EXECUTE FUNCTION ledger_check_transaction()"
        )
    for table in ("ledger_transaction", "ledger_entry", "audit_log_ledger_link"):
        op.execute(
            f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table}"
            " FOR EACH ROW EXECUTE FUNCTION accounts_wallet_reject_change()"
        )

    op.execute(
        f"""
        INSERT INTO ledger_account (id, code, account_type, normal_side) VALUES
            ('{FEE_INCOME_ID}', 'FEE_INCOME', 'FEE_INCOME', 'CREDIT'),
            ('{TOPUP_CLEARING_ID}', 'TOPUP_CLEARING', 'TOPUP_CLEARING', 'DEBIT')
        """
    )
    # Wallets created before this revision get their two ledger accounts.
    op.execute(
        """
        INSERT INTO ledger_account (id, code, account_type, normal_side, wallet_id)
        SELECT gen_random_uuid(), 'WALLET:' || w.id || ':' || k.kind, 'WALLET_' || k.kind,
               'CREDIT', w.id
          FROM wallet w CROSS JOIN (VALUES ('AVAILABLE'), ('HELD')) AS k(kind)
        """
    )


def downgrade() -> None:
    op.drop_table("audit_log_ledger_link")
    op.drop_table("ledger_entry")
    op.drop_table("ledger_transaction")
    op.drop_table("ledger_account")
    op.execute("DROP FUNCTION ledger_check_transaction()")
