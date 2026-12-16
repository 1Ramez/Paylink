"""Observer listener for payment events that create customer notifications."""

from uuid import UUID, uuid4

from paylink.events.bus import EventBus
from paylink.events.events import (
    PaymentCompleted,
    PaymentEvent,
    PaymentFailed,
    PaymentUnknown,
)
from paylink.modules.notifications.api import Accounts
from paylink.modules.notifications.application.commands import (
    ChannelProvider,
    NotificationRepository,
    RetryScheduler,
    SendNotificationCommand,
)
from paylink.modules.notifications.domain.templates import MESSAGE_TEMPLATES
from paylink.modules.notifications.infrastructure.models import Notification


class NotificationListener:
    def __init__(
        self,
        accounts: Accounts,
        sms_provider: ChannelProvider,
        push_provider: ChannelProvider,
        repository: NotificationRepository,
        retry_scheduler: RetryScheduler,
        event_bus: EventBus | None = None,
    ) -> None:
        self.accounts = accounts
        self.sms_provider = sms_provider
        self.push_provider = push_provider
        self.repository = repository
        self.retry_scheduler = retry_scheduler
        if event_bus is not None:
            self.subscribe(event_bus)

    def handle(self, event: PaymentEvent) -> None:
        if isinstance(event, PaymentUnknown):
            return
        if isinstance(event, PaymentCompleted):
            event_type = "PAYMENT_COMPLETED"
            template = MESSAGE_TEMPLATES["en"][event_type]
            body = template.format(
                reference=event.reference, amount=format(event.amount, ".2f")
            )
        elif isinstance(event, PaymentFailed):
            event_type = "PAYMENT_FAILED"
            template = MESSAGE_TEMPLATES["en"][event_type]
            body = template.format(
                reference=event.reference,
                amount=format(event.amount, ".2f"),
                reason=event.reason,
            )
        else:
            return

        contact = self.accounts.get_contact(event.payer_id)
        self._send(event.payment_id, event_type, body, "SMS", contact.phone, self.sms_provider)
        self._send(
            event.payment_id, event_type, body, "PUSH", contact.push_token, self.push_provider
        )

    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(PaymentCompleted, self.handle)
        event_bus.subscribe(PaymentFailed, self.handle)
        event_bus.subscribe(PaymentUnknown, self.handle)

    def _send(
        self,
        payment_id: UUID,
        event_type: str,
        body: str,
        channel: str,
        destination: str,
        provider: ChannelProvider,
    ) -> None:
        if self.repository.find(payment_id, channel, event_type) is not None:
            return

        notification = Notification(
            id=uuid4(),
            payment_id=payment_id,
            channel=channel,
            event_type=event_type,
            template_code=event_type.lower(),
            body=body,
            status="PENDING",
            attempt_count=0,
        )
        if not self.repository.add(notification):
            return
        SendNotificationCommand(
            notification, destination, provider, self.repository, self.retry_scheduler
        ).execute()
