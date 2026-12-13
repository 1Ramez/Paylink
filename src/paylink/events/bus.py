"""The event bus interfaces and the in-process implementation (Observer pattern)."""
import logging
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

logger = logging.getLogger(__name__)

Handler = Callable[[Any], None]


@runtime_checkable
class EventPublisher(Protocol):
    """What a module needs to announce an event."""

    def publish(self, event: object) -> None: ...


@runtime_checkable
class EventBus(EventPublisher, Protocol):
    """What a module needs to listen for events (and to publish them)."""

    def subscribe(self, event_type: type, handler: Handler) -> None: ...


class InProcessEventBus:
    """Calls the handlers of an event in the same process, in subscription order.

    A handler is called for events that are instances of the type it subscribed to,
    so subscribing to `PaymentEvent` receives every payment event.
    """

    def __init__(self) -> None:
        self._subscribers: list[tuple[type, Handler]] = []

    def subscribe(self, event_type: type, handler: Handler) -> None:
        self._subscribers.append((event_type, handler))

    def publish(self, event: object) -> None:
        for event_type, handler in list(self._subscribers):
            if not isinstance(event, event_type):
                continue
            try:
                handler(event)
            except Exception:
                logger.exception("Handler %r failed for %s", handler, type(event).__name__)
