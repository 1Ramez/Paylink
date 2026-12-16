"""SQLAlchemy models of biller_integration. It owns no business data, only the technical
record of biller callbacks used to ignore duplicates (FR-14)."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class BillerCallbackRow(Base):
    __tablename__ = "biller_callback"
    __table_args__ = (
        UniqueConstraint("biller_code", "reference", name="biller_callback_biller_reference_key"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    biller_code: Mapped[str] = mapped_column(String(50))
    reference: Mapped[str] = mapped_column(String(100))
    outcome: Mapped[str] = mapped_column(String(10))
    code: Mapped[str | None] = mapped_column(String(50))
    reason: Mapped[str | None] = mapped_column(String(300))
    biller_reference: Mapped[str | None] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSONB)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duplicate_count: Mapped[int] = mapped_column(Integer)
    last_duplicate_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
