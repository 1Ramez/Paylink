"""RabbitMQ-backed implementation of the shared event bus interface."""
import json
import logging
from collections.abc import Callable
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from paylink.events.bus import Handler
from paylink.events.events import (
    PaymentCompleted,
    PaymentFailed,
    PaymentUnknown,
    SettlementFileReceived,
)

logger = logging.getLogger(__name__)

EVENT_EXCHANGE = "paylink.events"
RETRY_EXCHANGE = "paylink.events.retry"
DEAD_LETTER_EXCHANGE = "paylink.events.dead"
RETRY_HEADER = "x-paylink-retries"
MAX_RETRIES = 3
RETRY_DELAY_MS = 1000

_EVENT_ROUTING_KEYS: dict[type, str] = {
    PaymentCompleted: "payment.completed",
    PaymentFailed: "payment.failed",
    PaymentUnknown: "payment.unknown",
    SettlementFileReceived: "settlement.file_received",
}
_ROUTING_KEY_EVENTS = {value: key for key, value in _EVENT_ROUTING_KEYS.items()}
_CONSUMER_QUEUES = {
    "notifications": "paylink.notifications",
    "reconciliation": "paylink.reconciliation",
}
_CONSUMER_ROUTING_KEYS = {
    "notifications": ("payment.completed", "payment.failed", "payment.unknown"),
    "reconciliation": ("settlement.file_received",),
}

PropertiesFactory = Callable[..., object]


class EventSerializationError(ValueError):
    """A broker message cannot be decoded as a supported PayLink event."""


class BrokerPublishError(RuntimeError):
    """RabbitMQ did not confirm a message publish."""


def _json_default(value: object) -> str:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, UUID)):
        return value.isoformat() if isinstance(value, (datetime, date)) else str(value)
    raise TypeError(f"Unsupported event field value: {type(value).__name__}")


def serialize_event(event: object) -> tuple[str, bytes]:
    """Return the topic routing key and JSON body for a supported event."""
    event_type = type(event)
    routing_key = _EVENT_ROUTING_KEYS.get(event_type)
    if routing_key is None or not is_dataclass(event):
        raise EventSerializationError(f"Unsupported event type: {event_type.__name__}")
    payload = {field.name: getattr(event, field.name) for field in fields(event)}
    return routing_key, json.dumps(payload, default=_json_default).encode("utf-8")


def deserialize_event(routing_key: str, body: bytes) -> object:
    """Recreate the frozen event dataclass from its routing key and JSON body."""
    event_type = _ROUTING_KEY_EVENTS.get(routing_key)
    if event_type is None:
        raise EventSerializationError(f"Unknown event routing key: {routing_key}")
    try:
        payload = json.loads(body)
        if event_type in (PaymentCompleted, PaymentFailed, PaymentUnknown):
            payload["payment_id"] = UUID(payload["payment_id"])
            payload["payer_id"] = UUID(payload["payer_id"])
            payload["amount"] = Decimal(payload["amount"])
            payload["occurred_at"] = datetime.fromisoformat(
                payload["occurred_at"].replace("Z", "+00:00")
            )
        else:
            payload["business_date"] = date.fromisoformat(payload["business_date"])
        return event_type(**payload)
    except (
        AttributeError,
        InvalidOperation,
        KeyError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        raise EventSerializationError(
            f"Invalid payload for event routing key {routing_key}."
        ) from exc


def _pika_properties(**values: object) -> object:
    try:
        import pika
    except ImportError as exc:
        raise RuntimeError("RabbitMQ mode requires the 'pika' package.") from exc
    return pika.BasicProperties(**values)


class BrokerEventBus:
    """RabbitMQ publisher and one named durable queue consumer.

    Set `consumer_name` to `notifications` or `reconciliation` in worker processes. Producers
    omit it. Handler failures are retried three times after the first delivery, then dead-lettered.
    """

    def __init__(
        self,
        broker_url: str,
        *,
        consumer_name: str | None = None,
        channel: Any | None = None,
        properties_factory: PropertiesFactory | None = None,
    ) -> None:
        if consumer_name is not None and consumer_name not in _CONSUMER_QUEUES:
            raise ValueError(f"Unsupported broker consumer: {consumer_name}")
        self.consumer_name = consumer_name
        self._handlers: list[tuple[type, Handler]] = []
        self._properties_factory = properties_factory or _pika_properties
        self._connection: Any | None = None
        self._owns_connection = channel is None
        if channel is None:
            try:
                import pika
            except ImportError as exc:
                raise RuntimeError("RabbitMQ mode requires the 'pika' package.") from exc
            self._connection = pika.BlockingConnection(pika.URLParameters(broker_url))
            channel = self._connection.channel()
        self._channel = channel
        self._channel.confirm_delivery()
        self._declare_topology()

    @property
    def connection(self) -> Any:
        if self._connection is None:
            raise RuntimeError("No RabbitMQ connection is available for an injected channel.")
        return self._connection

    def subscribe(self, event_type: type, handler: Handler) -> None:
        if event_type not in _EVENT_ROUTING_KEYS:
            raise ValueError(f"Unsupported event type: {event_type.__name__}")
        self._handlers.append((event_type, handler))

    def publish(self, event: object) -> None:
        routing_key, body = serialize_event(event)
        self._publish(
            EVENT_EXCHANGE,
            routing_key,
            body,
            {RETRY_HEADER: 0},
        )

    def start_consuming(self) -> None:
        if self.consumer_name is None:
            raise RuntimeError("A consumer_name is required to start consuming.")
        if not self._handlers:
            raise RuntimeError("Subscribe at least one handler before consuming.")

        queue = _CONSUMER_QUEUES[self.consumer_name]
        subscribed_keys = {_EVENT_ROUTING_KEYS[event_type] for event_type, _ in self._handlers}
        if not subscribed_keys.issubset(_CONSUMER_ROUTING_KEYS[self.consumer_name]):
            raise ValueError(f"Unsupported event subscription for {self.consumer_name}.")
        self._channel.basic_qos(prefetch_count=1)
        self._channel.basic_consume(
            queue=queue, on_message_callback=self._on_message, auto_ack=False
        )
        self._channel.start_consuming()

    def close(self) -> None:
        if self._owns_connection and self._connection is not None and self._connection.is_open:
            self._connection.close()

    def _declare_topology(self) -> None:
        self._channel.exchange_declare(
            exchange=EVENT_EXCHANGE, exchange_type="topic", durable=True
        )
        self._channel.exchange_declare(
            exchange=RETRY_EXCHANGE, exchange_type="topic", durable=True
        )
        self._channel.exchange_declare(
            exchange=DEAD_LETTER_EXCHANGE, exchange_type="direct", durable=True
        )
        for consumer_name, queue in _CONSUMER_QUEUES.items():
            retry_queue = f"{queue}.retry"
            dead_queue = f"{queue}.dead"
            self._channel.queue_declare(
                queue=queue,
                durable=True,
                arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
            )
            self._channel.queue_declare(
                queue=retry_queue,
                durable=True,
                arguments={
                    "x-message-ttl": RETRY_DELAY_MS,
                    "x-dead-letter-exchange": "",
                    "x-dead-letter-routing-key": queue,
                },
            )
            self._channel.queue_declare(queue=dead_queue, durable=True)
            self._channel.queue_bind(
                queue=retry_queue,
                exchange=RETRY_EXCHANGE,
                routing_key=f"{consumer_name}.#",
            )
            self._channel.queue_bind(
                queue=dead_queue,
                exchange=DEAD_LETTER_EXCHANGE,
                routing_key=dead_queue,
            )
            for routing_key in _CONSUMER_ROUTING_KEYS[consumer_name]:
                self._channel.queue_bind(
                    queue=queue, exchange=EVENT_EXCHANGE, routing_key=routing_key
                )

    def _publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        headers: dict[str, object],
    ) -> None:
        confirmed = self._channel.basic_publish(
            exchange=exchange,
            routing_key=routing_key,
            body=body,
            properties=self._properties_factory(
                content_type="application/json",
                delivery_mode=2,
                headers=headers,
            ),
            mandatory=True,
        )
        if confirmed is False:
            raise BrokerPublishError(f"RabbitMQ did not confirm publish to {routing_key}.")

    def _on_message(self, channel: Any, method: Any, properties: Any, body: bytes) -> None:
        routing_key = method.routing_key
        try:
            event = deserialize_event(routing_key, body)
        except EventSerializationError as exc:
            self._dead_letter(channel, method, properties, body, str(exc))
            return

        handlers = [
            handler for event_type, handler in self._handlers if isinstance(event, event_type)
        ]
        if not handlers:
            self._dead_letter(channel, method, properties, body, "No handler is registered.")
            return

        try:
            for handler in handlers:
                handler(event)
        except Exception as exc:
            logger.exception(
                "Broker event handler failed for %s on queue %s",
                routing_key,
                self.consumer_name,
            )
            headers = dict(properties.headers or {})
            try:
                retry_count = int(headers.get(RETRY_HEADER, 0))
            except (TypeError, ValueError):
                self._dead_letter(
                    channel, method, properties, body, "Invalid retry-count header."
                )
                return
            if retry_count < 0:
                self._dead_letter(channel, method, properties, body, "Invalid retry count.")
                return
            if retry_count < MAX_RETRIES:
                headers[RETRY_HEADER] = retry_count + 1
                headers["x-paylink-last-error"] = str(exc)
                retry_routing_key = f"{self.consumer_name}.{routing_key}"
                self._publish(RETRY_EXCHANGE, retry_routing_key, body, headers)
            else:
                self._dead_letter(channel, method, properties, body, str(exc))
                return
        channel.basic_ack(delivery_tag=method.delivery_tag)

    def _dead_letter(
        self, channel: Any, method: Any, properties: Any, body: bytes, reason: str
    ) -> None:
        headers = dict(properties.headers or {})
        headers["x-paylink-error"] = reason
        queue = _CONSUMER_QUEUES[self.consumer_name or ""]
        dead_queue = f"{queue}.dead"
        self._publish(DEAD_LETTER_EXCHANGE, dead_queue, body, headers)
        channel.basic_ack(delivery_tag=method.delivery_tag)
