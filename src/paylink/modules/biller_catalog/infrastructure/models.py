"""SQLAlchemy models of biller_catalog. This module owns these tables (er.puml, M3).

CHECK constraints live in the migrations too (autogenerate does not compare them).
"""
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class BillerRow(Base):
    __tablename__ = "biller"
    __table_args__ = (UniqueConstraint("code", name="biller_code_key"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    services: Mapped[list["ServiceRow"]] = relationship(
        back_populates="biller", order_by="ServiceRow.code", cascade="all, delete-orphan"
    )


class ServiceRow(Base):
    __tablename__ = "service"
    __table_args__ = (
        UniqueConstraint("biller_id", "code", name="service_biller_code_key"),
        CheckConstraint("min_amount > 0 AND min_amount <= max_amount", name="service_amounts_ck"),
        CheckConstraint(
            "category IN ('ELECTRICITY', 'WATER', 'MOBILE', 'INTERNET')", name="service_category_ck"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    biller_id: Mapped[UUID] = mapped_column(ForeignKey("biller.id", name="service_biller_id_fkey"))
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20))
    min_amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    max_amount: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    active: Mapped[bool] = mapped_column(Boolean)

    biller: Mapped[BillerRow] = relationship(back_populates="services")
    input_fields: Mapped[list["ServiceInputFieldRow"]] = relationship(
        order_by="ServiceInputFieldRow.position", cascade="all, delete-orphan"
    )


class ServiceInputFieldRow(Base):
    __tablename__ = "service_input_field"
    __table_args__ = (
        UniqueConstraint("service_id", "name", name="service_input_field_service_name_key"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    service_id: Mapped[UUID] = mapped_column(
        ForeignKey("service.id", name="service_input_field_service_id_fkey")
    )
    name: Mapped[str] = mapped_column(String(50))
    label: Mapped[str] = mapped_column(String(100))
    pattern: Mapped[str | None] = mapped_column(String(200))
    required: Mapped[bool] = mapped_column(Boolean)
    position: Mapped[int] = mapped_column(Integer)
