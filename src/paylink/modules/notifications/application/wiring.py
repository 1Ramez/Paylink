"""Runtime registration for the Notifications Observer listener."""

from paylink.events.bus import EventBus
from paylink.modules.notifications.api import Accounts
from paylink.modules.notifications.application.commands import (
    ChannelProvider,
    NotificationRepository,
    RetryScheduler,
)
from paylink.modules.notifications.application.listener import NotificationListener


def register_notifications(
    bus: EventBus,
    accounts: Accounts,
    sms_provider: ChannelProvider,
    push_provider: ChannelProvider,
    repository: NotificationRepository,
    retry_scheduler: RetryScheduler,
) -> NotificationListener:
    listener = NotificationListener(
        accounts, sms_provider, push_provider, repository, retry_scheduler
    )
    listener.subscribe(bus)
    return listener
