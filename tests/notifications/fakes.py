"""In-memory collaborators for notification listener tests."""

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from paylink.modules.notifications.application.commands import ChannelProviderError


class ProviderDown(ChannelProviderError):
    """A simulated channel provider outage."""


@dataclass
class FakeNotification:
    payment_id: UUID
    channel: str
    event_type: str
    body: str
    id: UUID = field(default_factory=uuid4)
    status: str = "PENDING"
    attempt_count: int = 0


class FakeSmsProvider:
    def __init__(self, outcomes: Iterable[str | ProviderDown] = ()) -> None:
        self.outcomes = deque(outcomes)
        self.calls: list[tuple[str, str]] = []

    def send(self, destination: str, body: str) -> None:
        self.calls.append((destination, body))
        outcome = self.outcomes.popleft() if self.outcomes else "ok"
        if isinstance(outcome, ProviderDown):
            raise outcome


class FakePushProvider:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def send(self, destination: str, body: str) -> None:
        self.calls.append((destination, body))


class InMemoryNotificationRepository:
    def __init__(self) -> None:
        self.notifications: list[FakeNotification] = []
        self.attempts: dict[UUID, list[tuple[str, str | None]]] = {}

    def find(self, payment_id: UUID, channel: str, event_type: str) -> FakeNotification | None:
        return next(
            (
                notification
                for notification in self.notifications
                if (
                    notification.payment_id,
                    notification.channel,
                    notification.event_type,
                )
                == (payment_id, channel, event_type)
            ),
            None,
        )

    def add(self, notification: FakeNotification) -> bool:
        if self.find(notification.payment_id, notification.channel, notification.event_type):
            return False
        self.notifications.append(notification)
        return True

    def save(self, notification: FakeNotification) -> None:
        if notification not in self.notifications:
            self.notifications.append(notification)

    def record_attempt(
        self, notification: FakeNotification, outcome: str, provider_error: str | None
    ) -> None:
        self.attempts.setdefault(notification.id, []).append((outcome, provider_error))


class FakeRetryScheduler:
    def __init__(self) -> None:
        self.delays: list[int] = []
        self.callbacks: deque[Callable[[], None]] = deque()

    def schedule(self, delay_seconds: int, callback: Callable[[], None]) -> None:
        self.delays.append(delay_seconds)
        self.callbacks.append(callback)

    def run_all(self, max_callbacks: int = 20) -> None:
        for _ in range(max_callbacks):
            if not self.callbacks:
                return
            self.callbacks.popleft()()
        if self.callbacks:
            raise AssertionError("Retry scheduler exceeded its callback limit")
