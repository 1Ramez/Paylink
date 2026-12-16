"""Run the Notifications RabbitMQ consumer."""
import logging
from collections.abc import Callable
from threading import Lock, Timer, current_thread
from typing import Any

from sqlalchemy.orm import Session

from paylink.events.broker import BrokerEventBus
from paylink.events.events import PaymentCompleted, PaymentFailed, PaymentUnknown
from paylink.events.factory import create_event_bus
from paylink.modules.accounts_wallet.api import accounts_for
from paylink.modules.notifications.application.listener import NotificationListener
from paylink.modules.notifications.infrastructure.providers import (
    MockPushProvider,
    MockSmsProvider,
)
from paylink.modules.notifications.infrastructure.repository import SqlNotificationRepository
from paylink.shared.db import get_session_factory

logger = logging.getLogger(__name__)


class ConnectionRetryScheduler:
    """Run scheduled retries on Pika's connection thread using the worker's session."""

    def __init__(self, connection: Any, session: Session) -> None:
        self._connection = connection
        self._session = session
        self._lock = Lock()
        self._timers: set[Timer] = set()
        self._closed = False

    def schedule(self, delay_seconds: int, callback: Callable[[], None]) -> None:
        timer = Timer(delay_seconds, self._enqueue, args=(callback,))
        timer.daemon = True
        with self._lock:
            if self._closed:
                raise RuntimeError("Notification retry scheduler is closed.")
            self._timers.add(timer)
        timer.start()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            timers = tuple(self._timers)
            self._timers.clear()
        for timer in timers:
            timer.cancel()

    def _enqueue(self, callback: Callable[[], None]) -> None:
        with self._lock:
            self._timers.discard(current_thread())
            if self._closed:
                return
        try:
            self._connection.add_callback_threadsafe(lambda: self._run(callback))
        except Exception:
            logger.exception("Could not enqueue notification retry on the broker connection.")

    def _run(self, callback: Callable[[], None]) -> None:
        with self._lock:
            if self._closed:
                return
        try:
            callback()
            self._session.commit()
        except Exception:
            self._session.rollback()
            logger.exception("Scheduled notification retry failed.")


def main() -> None:
    bus = create_event_bus(consumer_name="notifications")
    if not isinstance(bus, BrokerEventBus):
        raise RuntimeError("The Notifications worker requires EVENT_BUS=broker.")

    session = get_session_factory()()
    scheduler = ConnectionRetryScheduler(bus.connection, session)
    listener = NotificationListener(
        accounts_for(session),
        MockSmsProvider(),
        MockPushProvider(),
        SqlNotificationRepository(session),
        scheduler,
    )

    def handle(event: object) -> None:
        try:
            listener.handle(event)
            session.commit()
        except Exception:
            session.rollback()
            raise

    for event_type in (PaymentCompleted, PaymentFailed, PaymentUnknown):
        bus.subscribe(event_type, handle)

    try:
        bus.start_consuming()
    finally:
        scheduler.close()
        session.close()
        bus.close()


if __name__ == "__main__":
    main()
