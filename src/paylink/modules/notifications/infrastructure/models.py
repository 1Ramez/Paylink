"""SQLAlchemy models of the Notifications tables."""
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


CHANNELS = ("SMS", "PUSH", "EMAIL")
EVENT_TYPES = ("PAYMENT_COMPLETED", "PAYMENT_FAILED")
STATUSES = ("PENDING", "SENT", "UNDELIVERED")
OUTCOMES = ("SENT", "FAILED")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Notification(Base):
    """One message to send for one payment event on one channel."""

    __tablename__ = "notification"
    __table_args__ = (
        UniqueConstraint(
            "payment_id", "channel", "event_type", name="uq_notification_payment_channel_event"
        ),
        CheckConstraint(_one_of("channel", CHANNELS), name="ck_notification_channel"),
        CheckConstraint(_one_of("event_type", EVENT_TYPES), name="ck_notification_event_type"),
        CheckConstraint(_one_of("status", STATUSES), name="ck_notification_status"),
        CheckConstraint("attempt_count BETWEEN 0 AND 4", name="ck_notification_attempt_count"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Cross-module reference (payment is owned by payment_processing, ADR 0002). The database
    # FK lives in migration notifications_0001; the ORM column is a plain UUID because each
    # module has its own SQLAlchemy metadata and SQLAlchemy cannot resolve another module's
    # table when this module flushes on its own (the notifications worker).
    payment_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    channel: Mapped[str] = mapped_column(String(10))
    event_type: Mapped[str] = mapped_column(String(30))
    template_code: Mapped[str] = mapped_column(String(50))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(15), default="PENDING", server_default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class NotificationAttempt(Base):
    """One try to deliver a notification (attempt 1 is the first, 2 to 4 are retries)."""

    __tablename__ = "notification_attempt"
    __table_args__ = (
        UniqueConstraint(
            "notification_id", "attempt_number", name="uq_notification_attempt_number"
        ),
        CheckConstraint(
            "attempt_number BETWEEN 1 AND 4", name="ck_notification_attempt_attempt_number"
        ),
        CheckConstraint(_one_of("outcome", OUTCOMES), name="ck_notification_attempt_outcome"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notification.id", name="fk_notification_attempt_notification_id")
    )
    attempt_number: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(10))
    provider_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
