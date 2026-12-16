"""Commands for sending and retrying an individual notification."""

import logging
from collections.abc import Callable
from typing import Protocol
from uuid import UUID

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 4
RETRY_DELAY_SECONDS = 60


class ChannelProviderError(Exception):
    """A channel provider rejected or could not deliver a notification."""


class ChannelProvider(Protocol):
    def send(self, destination: str, body: str) -> None: ...


class NotificationRecord(Protocol):
    id: UUID
    payment_id: UUID
    channel: str
    event_type: str
    body: str
    status: str
    attempt_count: int


class NotificationRepository(Protocol):
    def find(
        self, payment_id: UUID, channel: str, event_type: str
    ) -> NotificationRecord | None: ...

    def add(self, notification: NotificationRecord) -> bool: ...

    def save(self, notification: NotificationRecord) -> None: ...

    def record_attempt(
        self, notification: NotificationRecord, outcome: str, provider_error: str | None
    ) -> None: ...


class RetryScheduler(Protocol):
    def schedule(self, delay_seconds: int, callback: Callable[[], None]) -> None: ...


class SendNotificationCommand:
    """Deliver one channel notification, scheduling retries for provider failures."""

    def __init__(
        self,
        notification: NotificationRecord,
        destination: str,
        provider: ChannelProvider,
        repository: NotificationRepository,
        retry_scheduler: RetryScheduler,
    ) -> None:
        self.notification = notification
        self.destination = destination
        self.provider = provider
        self.repository = repository
        self.retry_scheduler = retry_scheduler
        self.attempt_count = notification.attempt_count

    def execute(self) -> None:
        self.attempt_count += 1
        self.notification.attempt_count = self.attempt_count
        retry = False
        provider_error: str | None = None

        try:
            self.provider.send(self.destination, self.notification.body)
        except ChannelProviderError as exc:
            provider_error = str(exc)
            logger.exception(
                "Notification delivery failed for payment %s on %s",
                self.notification.payment_id,
                self.notification.channel,
            )
            if self.attempt_count >= MAX_ATTEMPTS:
                self.notification.status = "UNDELIVERED"
            else:
                retry = True
        else:
            self.notification.status = "SENT"

        outcome = "FAILED" if provider_error is not None else "SENT"
        self.repository.record_attempt(self.notification, outcome, provider_error)
        self.repository.save(self.notification)
        if retry:
            self.retry_scheduler.schedule(RETRY_DELAY_SECONDS, self.execute)
