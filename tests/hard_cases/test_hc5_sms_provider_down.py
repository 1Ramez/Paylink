"""Hard case 5 (brief 2.7): the SMS provider is down when a payment completes.

Required outcome: the payment still completes; the SMS is retried and finally marked undelivered.
"""
from paylink.events.bus import InProcessEventBus
from paylink.modules.notifications.application.wiring import register_notifications
from tests.events.samples import PAYER_ID, PAYMENT_ID
from tests.fakes.accounts import DEFAULT_CONTACT, FakeAccounts
from tests.fakes.payment_service import FakePaymentService
from tests.notifications.fakes import (
    FakePushProvider,
    FakeRetryScheduler,
    FakeSmsProvider,
    InMemoryNotificationRepository,
    ProviderDown,
)


def test_payment_completes_and_sms_is_marked_undelivered_when_sms_provider_is_down():
    bus = InProcessEventBus()
    sms = FakeSmsProvider((ProviderDown("SMS provider is unavailable"),) * 4)
    push = FakePushProvider()
    repository = InMemoryNotificationRepository()
    scheduler = FakeRetryScheduler()
    register_notifications(
        bus,
        FakeAccounts({PAYER_ID: DEFAULT_CONTACT}),
        sms,
        push,
        repository,
        scheduler,
    )
    payment = FakePaymentService(bus)

    published = payment.complete()
    scheduler.run_all()

    assert published.payment_id == PAYMENT_ID
    assert payment.state == "Completed"
    sms_notification = repository.find(PAYMENT_ID, "SMS", "PAYMENT_COMPLETED")
    assert sms_notification is not None
    assert sms_notification.attempt_count == 4
    assert sms_notification.status == "UNDELIVERED"
    assert len(sms.calls) == 4
    push_notification = repository.find(PAYMENT_ID, "PUSH", "PAYMENT_COMPLETED")
    assert push_notification is not None
    assert push_notification.status == "SENT"
    assert len(push.calls) == 1
