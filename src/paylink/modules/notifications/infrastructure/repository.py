"""SQLAlchemy repository for notification delivery and status queries."""

from uuid import UUID

from sqlalchemy import Column, MetaData, String, Table, Uuid, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from paylink.modules.notifications.application.commands import NotificationRecord
from paylink.modules.notifications.infrastructure.models import (
    Notification,
    NotificationAttempt,
)

_PAYMENT_TABLE = Table(
    "payment",
    MetaData(),
    Column("id", Uuid, primary_key=True),
    Column("reference", String(80), nullable=False),
    Column("payer_id", Uuid, nullable=False),
)


class SqlNotificationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def find(
        self, payment_id: UUID, channel: str, event_type: str
    ) -> Notification | None:
        query = select(Notification).where(
            Notification.payment_id == payment_id,
            Notification.channel == channel,
            Notification.event_type == event_type,
        )
        return self._session.scalar(query)

    def add(self, notification: NotificationRecord) -> bool:
        """Insert once; the database uniqueness constraint arbitrates concurrent deliveries."""
        try:
            with self._session.begin_nested():
                self._session.add(notification)
                self._session.flush()
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == "uq_notification_payment_channel_event":
                return False
            if (
                self._session.bind is not None
                and self._session.bind.dialect.name == "sqlite"
                and "UNIQUE constraint failed: notification.payment_id, "
                "notification.channel, notification.event_type" in str(exc.orig)
            ):
                return False
            raise
        return True

    def save(self, notification: NotificationRecord) -> None:
        self._session.add(notification)
        self._session.flush()

    def record_attempt(
        self, notification: NotificationRecord, outcome: str, provider_error: str | None
    ) -> None:
        self._session.add(
            NotificationAttempt(
                notification_id=notification.id,
                attempt_number=notification.attempt_count,
                outcome=outcome,
                provider_error=provider_error,
            )
        )
        self._session.flush()

    def for_payment_reference(
        self, reference: str, *, payer_id: UUID | None
    ) -> list[dict[str, object]]:
        last_error = (
            select(NotificationAttempt.provider_error)
            .where(NotificationAttempt.notification_id == Notification.id)
            .order_by(NotificationAttempt.attempt_number.desc())
            .limit(1)
            .scalar_subquery()
        )
        query = (
            select(
                Notification.channel,
                Notification.event_type,
                Notification.status,
                Notification.attempt_count,
                last_error.label("last_error"),
            )
            .join(_PAYMENT_TABLE, Notification.payment_id == _PAYMENT_TABLE.c.id)
            .where(_PAYMENT_TABLE.c.reference == reference)
            .order_by(Notification.channel, Notification.event_type)
        )
        if payer_id is not None:
            query = query.where(_PAYMENT_TABLE.c.payer_id == payer_id)
        rows = self._session.execute(query).mappings()
        return [dict(row) for row in rows]
