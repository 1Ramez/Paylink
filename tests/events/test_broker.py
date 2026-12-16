import json
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

import pytest

from paylink.events.broker import (
    DEAD_LETTER_EXCHANGE,
    EVENT_EXCHANGE,
    MAX_RETRIES,
    RETRY_EXCHANGE,
    BrokerEventBus,
    deserialize_event,
    serialize_event,
)
from paylink.events.events import (
    PaymentCompleted,
    PaymentFailed,
    PaymentUnknown,
    SettlementFileReceived,
)

PAYMENT_ID = UUID("00000000-0000-4000-8000-000000000001")
PAYER_ID = UUID("00000000-0000-4000-8000-000000000002")
OCCURRED_AT = datetime(2026, 12, 16, 10, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "event",
    [
        PaymentCompleted(PAYMENT_ID, "PL-1", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT),
        PaymentFailed(
            PAYMENT_ID, "PL-2", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT, "declined"
        ),
        PaymentUnknown(PAYMENT_ID, "PL-3", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT),
        SettlementFileReceived("ELECTROCO", date(2026, 12, 16), "settlements/day.csv"),
    ],
)
def test_event_serialization_round_trips_every_event(event):
    routing_key, body = serialize_event(event)

    assert deserialize_event(routing_key, body) == event
    if isinstance(event, (PaymentCompleted, PaymentFailed, PaymentUnknown)):
        assert json.loads(body)["amount"] == "12.30"


class FakeChannel:
    def __init__(self):
        self.acknowledgements: list[int] = []
        self.bindings: list[tuple[str, str, str]] = []
        self.consumers: dict[str, object] = {}
        self.published: list[dict[str, object]] = []
        self.queue_declarations: list[tuple[str, bool, dict | None]] = []
        self.auto_ack: bool | None = None

    def confirm_delivery(self):
        return None

    def exchange_declare(self, **kwargs):
        return None

    def queue_declare(self, queue, durable, arguments=None):
        self.queue_declarations.append((queue, durable, arguments))

    def queue_bind(self, queue, exchange, routing_key):
        self.bindings.append((queue, exchange, routing_key))

    def basic_qos(self, prefetch_count):
        return None

    def basic_consume(self, queue, on_message_callback, auto_ack):
        self.consumers[queue] = on_message_callback
        self.auto_ack = auto_ack

    def start_consuming(self):
        return None

    def basic_publish(self, exchange, routing_key, body, properties, mandatory):
        self.published.append(
            {
                "exchange": exchange,
                "routing_key": routing_key,
                "body": body,
                "properties": properties,
                "mandatory": mandatory,
            }
        )
        return True

    def basic_ack(self, delivery_tag):
        self.acknowledgements.append(delivery_tag)

    def deliver(self, routing_key, event, retries=0, queue="paylink.notifications"):
        _, body = serialize_event(event)
        properties = SimpleNamespace(headers={"x-paylink-retries": retries})
        method = SimpleNamespace(
            delivery_tag=len(self.acknowledgements) + 1, routing_key=routing_key
        )
        self.consumers[queue](self, method, properties, body)


def _bus(channel: FakeChannel) -> BrokerEventBus:
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="notifications",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    bus.subscribe(PaymentCompleted, lambda _event: None)
    bus.start_consuming()
    return bus


def test_consumer_uses_manual_ack_and_acknowledges_after_handler_succeeds():
    channel = FakeChannel()
    received: list[object] = []
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="notifications",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    bus.subscribe(PaymentCompleted, received.append)
    bus.start_consuming()
    event = PaymentCompleted(
        PAYMENT_ID, "PL-1", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT
    )

    channel.deliver("payment.completed", event)

    assert channel.auto_ack is False
    assert channel.acknowledgements == [1]
    assert received == [event]


def test_publisher_sends_persistent_json_message_to_event_exchange():
    channel = FakeChannel()
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    event = PaymentCompleted(
        PAYMENT_ID, "PL-1", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT
    )

    bus.publish(event)

    published = channel.published[0]
    assert published["exchange"] == EVENT_EXCHANGE
    assert published["routing_key"] == "payment.completed"
    assert published["properties"].delivery_mode == 2
    assert published["properties"].headers["x-paylink-retries"] == 0
    assert published["mandatory"] is True
    assert ("paylink.notifications", EVENT_EXCHANGE, "payment.completed") in channel.bindings
    assert (
        "paylink.reconciliation",
        EVENT_EXCHANGE,
        "settlement.file_received",
    ) in channel.bindings
    assert all(
        durable
        for queue, durable, _arguments in channel.queue_declarations
        if queue in {"paylink.notifications", "paylink.reconciliation"}
    )


def test_consumer_republishes_failed_delivery_for_retry_then_acknowledges():
    channel = FakeChannel()
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="notifications",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    bus.subscribe(PaymentCompleted, lambda _event: (_ for _ in ()).throw(RuntimeError("failed")))
    bus.start_consuming()
    event = PaymentCompleted(
        PAYMENT_ID, "PL-1", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT
    )

    channel.deliver("payment.completed", event)

    assert channel.acknowledgements == [1]
    assert len(channel.published) == 1
    published = channel.published[0]
    assert published["exchange"] == RETRY_EXCHANGE
    assert published["routing_key"] == "notifications.payment.completed"
    assert published["properties"].headers["x-paylink-retries"] == 1


def test_reconciliation_failure_retries_only_on_reconciliation_queue():
    channel = FakeChannel()
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="reconciliation",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    bus.subscribe(
        SettlementFileReceived,
        lambda _event: (_ for _ in ()).throw(RuntimeError("failed")),
    )
    bus.start_consuming()
    event = SettlementFileReceived("ELECTROCO", date(2026, 12, 16), "settlements/day.csv")

    channel.deliver(
        "settlement.file_received", event, queue="paylink.reconciliation"
    )

    assert channel.published[0]["routing_key"] == "reconciliation.settlement.file_received"
    assert (
        "paylink.reconciliation.retry",
        RETRY_EXCHANGE,
        "reconciliation.#",
    ) in channel.bindings
    assert (
        "paylink.notifications.retry",
        RETRY_EXCHANGE,
        "reconciliation.#",
    ) not in channel.bindings


def test_consumer_dead_letters_after_three_retries():
    channel = FakeChannel()
    bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="notifications",
        channel=channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    bus.subscribe(PaymentCompleted, lambda _event: (_ for _ in ()).throw(RuntimeError("failed")))
    bus.start_consuming()
    event = PaymentCompleted(
        PAYMENT_ID, "PL-1", PAYER_ID, "ELECTROCO", Decimal("12.30"), OCCURRED_AT
    )

    channel.deliver("payment.completed", event, retries=MAX_RETRIES)

    assert channel.acknowledgements == [1]
    assert channel.published[-1]["exchange"] == DEAD_LETTER_EXCHANGE
    assert channel.published[-1]["routing_key"] == "paylink.notifications.dead"


def test_notification_and_reconciliation_queues_are_durable():
    channel = FakeChannel()
    _bus(channel)
    reconciliation_channel = FakeChannel()
    reconciliation_bus = BrokerEventBus(
        "amqp://guest:guest@localhost:5672/%2F",
        consumer_name="reconciliation",
        channel=reconciliation_channel,
        properties_factory=lambda **values: SimpleNamespace(**values),
    )
    reconciliation_bus.subscribe(SettlementFileReceived, lambda _event: None)
    reconciliation_bus.start_consuming()

    assert ("paylink.notifications", True, {"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE}) in (
        channel.queue_declarations
    )
    assert (
        "paylink.reconciliation",
        True,
        {"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
    ) in reconciliation_channel.queue_declarations
