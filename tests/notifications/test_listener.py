from paylink.modules.notifications.application.listener import NotificationListener
from tests.events.samples import PAYER_ID, PAYMENT_ID, completed, failed, unknown
from tests.fakes.accounts import DEFAULT_CONTACT, FakeAccounts
from tests.notifications.fakes import (
    FakePushProvider,
    FakeRetryScheduler,
    FakeSmsProvider,
    InMemoryNotificationRepository,
    ProviderDown,
)


def _listener(outcomes: tuple[str | ProviderDown, ...] = ()):
    sms = FakeSmsProvider(outcomes)
    push = FakePushProvider()
    repository = InMemoryNotificationRepository()
    scheduler = FakeRetryScheduler()
    accounts = FakeAccounts({PAYER_ID: DEFAULT_CONTACT})
    listener = NotificationListener(accounts, sms, push, repository, scheduler)
    return listener, sms, push, repository, scheduler


def test_payment_completed_sends_one_sms_and_one_push():
    listener, sms, push, repository, _ = _listener()

    listener.handle(completed())

    assert len(sms.calls) == 1
    assert len(push.calls) == 1
    assert {notification.channel for notification in repository.notifications} == {"SMS", "PUSH"}


def test_payment_failed_sends_sms_and_push_with_failure_reason():
    listener, sms, push, _, _ = _listener()
    event = failed("Biller rejected the payment")

    listener.handle(event)

    assert len(sms.calls) == 1
    assert len(push.calls) == 1
    assert all(event.reason in body for _, body in sms.calls + push.calls)


def test_payment_unknown_sends_no_message():
    listener, sms, push, repository, _ = _listener()

    listener.handle(unknown())

    assert sms.calls == []
    assert push.calls == []
    assert repository.notifications == []


def test_duplicate_payment_event_sends_nothing_more():
    listener, sms, push, repository, _ = _listener()
    event = completed()

    listener.handle(event)
    listener.handle(event)

    assert len(sms.calls) == 1
    assert len(push.calls) == 1
    assert len(repository.notifications) == 2


def test_provider_failure_never_raises_or_changes_the_payment():
    listener, _, _, _, _ = _listener((ProviderDown("SMS unavailable"),))
    event = completed()
    original_event = (
        event.payment_id,
        event.reference,
        event.payer_id,
        event.biller_code,
        event.amount,
        event.occurred_at,
    )

    listener.handle(event)

    assert (
        event.payment_id,
        event.reference,
        event.payer_id,
        event.biller_code,
        event.amount,
        event.occurred_at,
    ) == original_event


def test_sms_is_retried_three_times_then_marked_undelivered():
    listener, sms, _, repository, scheduler = _listener(
        (ProviderDown("offline"),) * 4
    )

    listener.handle(completed())
    scheduler.run_all()

    notification = repository.find(PAYMENT_ID, "SMS", "PAYMENT_COMPLETED")
    assert len(sms.calls) == 4
    assert len(scheduler.delays) == 3
    assert notification is not None
    assert notification.attempt_count == 4
    assert notification.status == "UNDELIVERED"


def test_sms_retry_stops_and_marks_sent_when_provider_recovers():
    listener, sms, _, repository, scheduler = _listener(
        (ProviderDown("offline"), ProviderDown("still offline"), "ok")
    )

    listener.handle(completed())
    scheduler.run_all()

    notification = repository.find(PAYMENT_ID, "SMS", "PAYMENT_COMPLETED")
    assert len(sms.calls) == 3
    assert len(scheduler.delays) == 2
    assert notification is not None
    assert notification.attempt_count == 3
    assert notification.status == "SENT"


def test_push_is_sent_even_when_sms_provider_fails():
    listener, sms, push, repository, _ = _listener((ProviderDown("SMS unavailable"),))

    listener.handle(completed())

    sms_notification = repository.find(PAYMENT_ID, "SMS", "PAYMENT_COMPLETED")
    push_notification = repository.find(PAYMENT_ID, "PUSH", "PAYMENT_COMPLETED")
    assert len(sms.calls) == 1
    assert len(push.calls) == 1
    assert sms_notification is not None and sms_notification.status == "PENDING"
    assert push_notification is not None and push_notification.status == "SENT"
