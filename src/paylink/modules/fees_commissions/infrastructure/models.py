"""SQLAlchemy models of fees_commissions (er.puml, M1). fee_rule rows are never updated
(trigger in the migration): a change inserts version + 1."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class FeeRuleRow(Base):
    __tablename__ = "fee_rule"
    __table_args__ = (
        UniqueConstraint("service_id", "version", name="fee_rule_service_version_key"),
        UniqueConstraint("id", "version", name="fee_rule_id_version_key"),
        CheckConstraint("strategy_type IN ('FIXED', 'PERCENTAGE', 'TIERED')",
                        name="fee_rule_strategy_ck"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    service_id: Mapped[UUID] = mapped_column(Uuid)
    version: Mapped[int] = mapped_column(Integer)
    strategy_type: Mapped[str] = mapped_column(String(20))
    parameters: Mapped[dict] = mapped_column(JSONB)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by_staff_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PromotionRow(Base):
    __tablename__ = "promotion"
    __table_args__ = (CheckConstraint("end_at > start_at", name="promotion_window_ck"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    biller_code: Mapped[str] = mapped_column(String(50))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean)
    created_by_staff_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
