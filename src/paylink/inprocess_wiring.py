"""Start the event listeners inside the API process when EVENT_BUS=inprocess (local dev/tests).

For the Compose stack the app publishes to RabbitMQ and the two workers consume the events in
their own containers. When the bus is in-process (the default outside Compose), nothing else
subscribes, so this wiring registers the Notifications listener and the Reconciliation listener
on the API's shared in-process bus.
"""
import logging
from collections.abc import Callable
from threading import Lock, Timer

from sqlalchemy.orm import Session

from paylink import config

logger = logging.getLogger(__name__)


class LocalRetryScheduler:
    """Timer-based RetryScheduler that runs notification retries on the shared app session."""

    def __init__(self, session: Session, lock: Lock) -> None:
        self._session = session
        self._lock = lock
        self._timers: set[Timer] = set()
        self._closed = False

    def schedule(self, delay_seconds: int, callback: Callable[[], None]) -> None:
        timer = Timer(delay_seconds, self._fire, args=(callback,))
        timer.daemon = True
        with self._lock:
            if self._closed:
                raise RuntimeError("Notification retry scheduler is closed.")
            self._timers.add(timer)
        timer.start()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            timers, self._timers = tuple(self._timers), set()
        for timer in timers:
            timer.cancel()

    def _fire(self, callback: Callable[[], None]) -> None:
        with self._lock:
            if self._closed:
                return
            try:
                callback()
                self._session.commit()
            except Exception:
                self._session.rollback()
                logger.exception("Scheduled notification retry failed.")


def start_inprocess_listeners() -> Callable[[], None] | None:
    """Wire Notifications and Reconciliation listeners on the in-process bus.

    Returns a cleanup function, or None when the configured bus is the broker (workers subscribe).
    """
    if config.EVENT_BUS != "inprocess":
        return None
    from paylink.events.events import PaymentCompleted, PaymentFailed, PaymentUnknown
    from paylink.modules.accounts_wallet.api import accounts_for
    from paylink.modules.notifications.application.listener import NotificationListener
    from paylink.modules.notifications.infrastructure.providers import (
        MockPushProvider,
        MockSmsProvider,
    )
    from paylink.modules.notifications.infrastructure.repository import (
        SqlNotificationRepository,
    )
    from paylink.modules.payment_processing.api import payment_query_for_worker
    from paylink.modules.payment_processing.infrastructure.wiring import event_publisher
    from paylink.modules.reconciliation.application.wiring import register_reconciliation
    from paylink.shared.db import get_session_factory

    bus = event_publisher()
    factory = get_session_factory()
    session = factory()
    lock = Lock()
    scheduler = LocalRetryScheduler(session, lock)
    listener = NotificationListener(
        accounts_for(session), MockSmsProvider(), MockPushProvider(),
        SqlNotificationRepository(session), scheduler,
    )

    def handle(event: object) -> None:
        with lock:
            try:
                listener.handle(event)
                session.commit()
            except Exception:
                session.rollback()
                raise

    for event_type in (PaymentCompleted, PaymentFailed, PaymentUnknown):
        bus.subscribe(event_type, handle)
    register_reconciliation(bus, payment_query_for_worker(), factory)

    def stop() -> None:
        scheduler.close()
        session.close()

    logger.info("In-process event listeners registered on the API event bus.")
    return stop
