"""SQLAlchemy models of the Reconciliation tables."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


DIFFERENCE_TYPES = (
    "LISTED_BUT_FAILED",
    "COMPLETED_NOT_LISTED",
    "UNKNOWN_REFERENCE",
    "AMOUNT_MISMATCH",
)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class SettlementFile(Base):
    """A biller's settlement file for one business date."""

    __tablename__ = "settlement_file"
    __table_args__ = (
        UniqueConstraint("biller_id", "business_date", name="uq_settlement_file_biller_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Cross-module reference (biller is owned by biller_catalog, ADR 0002): the database FK
    # lives in migration reconciliation_0001; the ORM column stays a plain UUID because each
    # module has its own SQLAlchemy metadata.
    biller_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    business_date: Mapped[date] = mapped_column(Date)
    file_name: Mapped[str] = mapped_column(String(255))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SettlementEntry(Base):
    """One line of a settlement file.

    There is no foreign key to payment: the file may list references PayLink does not know.
    """

    __tablename__ = "settlement_entry"
    __table_args__ = (
        UniqueConstraint(
            "settlement_file_id", "payment_reference", name="uq_settlement_entry_file_reference"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    settlement_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("settlement_file.id", name="fk_settlement_entry_settlement_file_id")
    )
    payment_reference: Mapped[str] = mapped_column(String(64))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))


class ReconciliationReport(Base):
    """The daily report for one settlement file (it exists even with zero differences)."""

    __tablename__ = "reconciliation_report"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    settlement_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("settlement_file.id", name="fk_reconciliation_report_settlement_file_id"),
        unique=True,
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ReconciliationDifference(Base):
    """One difference between PayLink's payments and the settlement file."""

    __tablename__ = "reconciliation_difference"
    __table_args__ = (
        CheckConstraint(
            _one_of("difference_type", DIFFERENCE_TYPES), name="ck_reconciliation_difference_type"
        ),
        CheckConstraint(
            "payment_id IS NOT NULL OR settlement_entry_id IS NOT NULL",
            name="ck_reconciliation_difference_has_target",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reconciliation_report.id", name="fk_reconciliation_difference_report_id")
    )
    # Cross-module reference (payment is owned by payment_processing, ADR 0002): the database
    # FK lives in migration reconciliation_0001; the ORM column stays a plain UUID.
    payment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    settlement_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("settlement_entry.id", name="fk_reconciliation_difference_entry_id"),
        nullable=True,
    )
    difference_type: Mapped[str] = mapped_column(String(30))
    paylink_amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 2), nullable=True)
