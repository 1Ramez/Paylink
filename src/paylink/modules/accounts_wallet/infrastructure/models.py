"""SQLAlchemy models of accounts_wallet. This module owns these tables (er.puml, M1).

Base is this module's own DeclarativeBase, so its metadata stays separate from other modules.
CHECK constraints and triggers live in the migrations (autogenerate does not compare them).
"""
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class AppUser(Base):
    __tablename__ = "app_user"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_type: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(10))
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_level: Mapped[str | None] = mapped_column(String(10))
    terminal_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    push_token: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StaffAccount(Base):
    __tablename__ = "staff_account"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WalletRow(Base):
    """One wallet per user. No balance column: balances are sums of ledger entries."""

    __tablename__ = "wallet"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    """Append-only (trigger). resource_type/resource_id are logical references, no FK."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("audit_log_resource_idx", "resource_type", "resource_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    action_type: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(50))
    actor_type: Mapped[str] = mapped_column(String(10))
    actor_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("app_user.id"))
    actor_staff_id: Mapped[UUID | None] = mapped_column(ForeignKey("staff_account.id"))
    reason: Mapped[str] = mapped_column(String(500))
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[UUID] = mapped_column(Uuid)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LedgerAccount(Base):
    """An account of the ledger. Owner by type (CHECK in the migration):
    WALLET_AVAILABLE/WALLET_HELD have wallet_id, BILLER_PAYABLE has biller_code,
    FEE_INCOME/TOPUP_CLEARING have neither.

    biller_code is plain text, not a foreign key to biller_catalog's biller table: modules must
    not share foreign keys across bounded contexts (each module owns its tables and migrations).
    """

    __tablename__ = "ledger_account"
    __table_args__ = (
        Index(
            "ledger_account_wallet_type_key", "wallet_id", "account_type", unique=True,
            postgresql_where=text("wallet_id IS NOT NULL"),
        ),
        Index(
            "ledger_account_biller_type_key", "biller_code", "account_type", unique=True,
            postgresql_where=text("biller_code IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(String(100), unique=True)
    account_type: Mapped[str] = mapped_column(String(20))
    normal_side: Mapped[str] = mapped_column(String(6))
    wallet_id: Mapped[UUID | None] = mapped_column(ForeignKey("wallet.id"))
    biller_code: Mapped[str | None] = mapped_column(String(50))


class LedgerTransaction(Base):
    """Append-only. UNIQUE (type, reference) makes every money movement idempotent by ref.

    biller_code is set on HOLD so CAPTURE knows which BILLER_PAYABLE to credit [Guess].
    """

    __tablename__ = "ledger_transaction"
    __table_args__ = (
        UniqueConstraint("type", "reference", name="ledger_transaction_type_ref_key"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    type: Mapped[str] = mapped_column(String(12))
    reference: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(String(255))
    biller_code: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LedgerEntry(Base):
    __tablename__ = "ledger_entry"
    __table_args__ = (
        Index("ledger_entry_transaction_idx", "transaction_id"),
        Index("ledger_entry_account_idx", "account_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("ledger_transaction.id"))
    account_id: Mapped[UUID] = mapped_column(ForeignKey("ledger_account.id"))
    direction: Mapped[str] = mapped_column(String(6))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))


class AuditLogLedgerLink(Base):
    __tablename__ = "audit_log_ledger_link"

    audit_id: Mapped[int] = mapped_column(ForeignKey("audit_log.id"), primary_key=True)
    ledger_transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("ledger_transaction.id"), primary_key=True
    )


class AgentCommissionRow(Base):
    """One commission per payment (FR-17). payment_reference is text, not a foreign key: the
    payment table belongs to Payment Processing (M2) and modules do not share foreign keys.
    Status CHECKs are in the migration (PAID needs ledger_transaction_id and paid_at)."""

    __tablename__ = "agent_commission"
    __table_args__ = (
        UniqueConstraint("payment_reference", name="agent_commission_payment_reference_key"),
        UniqueConstraint("ledger_transaction_id",
                         name="agent_commission_ledger_transaction_id_key"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    agent_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id"))
    payment_reference: Mapped[str] = mapped_column(String(150))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    status: Mapped[str] = mapped_column(String(10))
    ledger_transaction_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ledger_transaction.id")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
