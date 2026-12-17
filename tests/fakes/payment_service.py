"""Fake Payment Service for the hard case 5 test.

It keeps the payment state and, when a payment completes, publishes PaymentCompleted on the
event bus. Tests use it in place of Payment Processing.
"""
from paylink.events.bus import EventPublisher
from paylink.events.events import PaymentCompleted
from tests.events.samples import completed


class FakePaymentService:
    def __init__(self, publisher: EventPublisher, state: str = "SentToBiller") -> None:
        self.publisher = publisher
        self.state = state

    def complete(self, event: PaymentCompleted | None = None) -> PaymentCompleted:
        """Complete the payment (set state Completed) and publish PaymentCompleted."""
        event = event or completed()
        self.state = "Completed"
        self.publisher.publish(event)
        return event
