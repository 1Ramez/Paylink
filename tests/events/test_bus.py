import logging

from paylink.events.bus import EventBus, EventPublisher, InProcessEventBus
from paylink.events.events import PaymentCompleted, PaymentEvent, PaymentFailed
from tests.events.samples import completed, failed, unknown


def test_all_subscribers_are_called_in_subscription_order():
    bus = InProcessEventBus()
    calls: list[str] = []
    bus.subscribe(PaymentCompleted, lambda e: calls.append("first"))
    bus.subscribe(PaymentCompleted, lambda e: calls.append("second"))

    bus.publish(completed())

    assert calls == ["first", "second"]


def test_handler_receives_the_published_event():
    bus = InProcessEventBus()
    received: list[object] = []
    bus.subscribe(PaymentFailed, received.append)
    event = failed(reason="Biller refused: error 12")

    bus.publish(event)

    assert received == [event]


def test_failing_handler_does_not_stop_the_others_and_does_not_raise(caplog):
    bus = InProcessEventBus()
    calls: list[str] = []

    def broken(event):
        raise RuntimeError("provider down")

    bus.subscribe(PaymentCompleted, lambda e: calls.append("before"))
    bus.subscribe(PaymentCompleted, broken)
    bus.subscribe(PaymentCompleted, lambda e: calls.append("after"))

    with caplog.at_level(logging.ERROR):
        bus.publish(completed())

    assert calls == ["before", "after"]
    assert "PaymentCompleted" in caplog.text


def test_event_with_no_subscribers_is_fine():
    bus = InProcessEventBus()

    bus.publish(completed())


def test_handler_is_not_called_for_other_event_types():
    bus = InProcessEventBus()
    calls: list[object] = []
    bus.subscribe(PaymentFailed, calls.append)

    bus.publish(completed())
    bus.publish(unknown())

    assert calls == []


def test_subscribing_to_the_base_type_receives_every_payment_event():
    bus = InProcessEventBus()
    received: list[object] = []
    bus.subscribe(PaymentEvent, received.append)
    events = [completed(), failed(), unknown()]

    for event in events:
        bus.publish(event)

    assert received == events


def test_handler_may_subscribe_while_an_event_is_published():
    bus = InProcessEventBus()
    calls: list[str] = []

    def subscribe_another(event):
        bus.subscribe(PaymentCompleted, lambda e: calls.append("late"))

    bus.subscribe(PaymentCompleted, subscribe_another)

    bus.publish(completed())
    assert calls == []

    bus.publish(completed())
    assert calls == ["late"]


def test_in_process_bus_satisfies_both_interfaces():
    bus = InProcessEventBus()

    assert isinstance(bus, EventPublisher)
    assert isinstance(bus, EventBus)
