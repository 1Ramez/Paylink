# Pattern note: Observer (Payment events and Notifications, Member 4)

Folder: `src/paylink/events/` (`bus.py`, `events.py`) and `src/paylink/modules/notifications/`
(`application/listener.py`, `application/wiring.py`). Payment Processing is the subject; Notifications and
Reconciliation are observers.

## Problem

When a payment finishes, two other parts must react to the same event: the customer gets an SMS and a push
message, and reconciliation compares the payment with the biller's settlement file later. The payment handler
must not know who listens, a slow or failing SMS provider must not fail or delay the payment (hard case 5), and
adding a channel or a new listener must not edit the payment code.

## Explanation: what is wrong with the direct-call version (three sentences)

A payment handler that calls `sms.send(...)` and `push.send(...)` itself hard-codes the list of listeners, so
every new channel or listener edits the payment code. A slow or failing provider raises inside that handler and
can roll back or delay the payment. And the same payment code has to be remembered in the callback, re-query and
direct flows, so each of them repeats the notification calls.

## Code before (the direct-call way)

**Assumption.** The prompt's `[PASTE YOUR DIRECT-CALL VERSION HERE]` placeholder was left unfilled,
and this repository never had a direct-call version: notifications were built Observer-first in M4-06
(`InProcessEventBus`), M4-11 (`NotificationListener`) and M4-12 (wiring). The snippet below is the
direct-call version the prompt describes, used as the "code before" for the note; the final code is
the real code in `src/paylink/events/` and `src/paylink/modules/notifications/`.

```python
def complete_payment(payment, wallet, sms, push, accounts):
    payment.move_to("Completed", "Biller confirmed the payment", now)
    wallet.capture(payment.reference)
    wallet.credit_fee_income(payment.reference, payment.fee_amount)
    payments.save(payment)
    contact = accounts.get_contact(payment.payer_id)
    body = f"Payment {payment.reference} for EGP {payment.amount} completed."
    sms.send(contact.phone, body)       # provider down -> raises inside the payment
    push.send(contact.push_token, body) # adding e-mail edits this function
```

Every new channel or listener edits `complete_payment`; a provider error propagates into the money path; the
same calls are repeated in the callback, re-query and direct flows.

## Final code (excerpts): publish an event, let the handlers subscribe

Roles: the **subject** is Payment Processing (`PayBill`, `ApplyBillerResult`, `RequeryRunner`), which
changes the payment to Completed, Failed or Unknown; the **observers** are the Notifications listener
(`NotificationListener`, SMS and push) and the Reconciliation listener (`ReconciliationListener`,
`SettlementFileReceived`); the bus (`EventBus`) is the subject's list of subscribers.

The payment side publishes a frozen event on a bus after the payment is saved (`PaymentCompleted`,
`PaymentFailed` and `PaymentUnknown` in `src/paylink/events/events.py`):

```python
@dataclass(frozen=True)
class PaymentEvent:
    payment_id: UUID
    reference: str
    payer_id: UUID
    biller_code: str
    amount: Decimal
    occurred_at: datetime

@dataclass(frozen=True)
class PaymentCompleted(PaymentEvent): ...
@dataclass(frozen=True)
class PaymentFailed(PaymentEvent):
    reason: str
@dataclass(frozen=True)
class PaymentUnknown(PaymentEvent): ...
```

`PayBill._finish` and `RequeryRunner._run` collect the event in `_Collecting` during the unit of work and call
`self.publisher.publish(event)` only after the commit succeeded
(`src/paylink/modules/payment_processing/application/pay_bill.py`, `requery.py`). `ApplyBillerResult` publishes
the `PaymentCompleted` or `PaymentFailed` event it builds (`application/results.py`).

The bus (`src/paylink/events/bus.py`, `InProcessEventBus` for one process, `BrokerEventBus` over RabbitMQ for
the workers) keeps a list of `(event_type, handler)` pairs. `publish` calls every handler subscribed to the
event's type; a handler that raises is logged and does not stop the other handlers or reach the publisher:

```python
class InProcessEventBus:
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
```

The Notifications listener subscribes to the three payment events and sends on each channel
(`src/paylink/modules/notifications/application/wiring.py` has the `register_notifications` helper
for the in-process bus; `src/paylink/workers/notifications.py` creates the listener and subscribes
it to its RabbitMQ consumer):

```python
class NotificationListener:
    def handle(self, event: PaymentEvent) -> None:
        if isinstance(event, PaymentUnknown):
            return
        if isinstance(event, PaymentCompleted):
            event_type = "PAYMENT_COMPLETED"
        elif isinstance(event, PaymentFailed):
            event_type = "PAYMENT_FAILED"
        else:
            return
        body = MESSAGE_TEMPLATES["en"][event_type].format(...)
        contact = self.accounts.get_contact(event.payer_id)
        self._send(event.payment_id, event_type, body, "SMS", contact.phone, self.sms_provider)
        self._send(event.payment_id, event_type, body, "PUSH", contact.push_token, self.push_provider)

    def subscribe(self, event_bus: EventBus) -> None:
        event_bus.subscribe(PaymentCompleted, self.handle)
        event_bus.subscribe(PaymentFailed, self.handle)
        event_bus.subscribe(PaymentUnknown, self.handle)
```

In the Compose stack the payment app is the publisher and `python -m paylink.workers.notifications` and
`python -m paylink.workers.reconciliation` are consumers on RabbitMQ queues (`paylink.notifications`,
`paylink.reconciliation`); in tests and single-process runs the same code uses `InProcessEventBus`.

## AI prompt and answer

Prompt (M4-06, Claude Sonnet 5.5): "Event dataclasses, an in-process Observer bus with subscribe and
publish (a failing handler must not stop the others), and the Notifications listener subscribing to
payment events." M4-11/M4-12 (Copilot Chat) added `NotificationListener` and
`register_notifications(bus, ...)`; Step 6 (M4-15) added `BrokerEventBus` behind the same `EventBus`
protocol. Answer: `PaymentEvent`/`PaymentCompleted`/`PaymentFailed`/`PaymentUnknown`,
`InProcessEventBus`, `NotificationListener.handle`/`subscribe`.

## Critique

- Kept: the payment code only knows `EventPublisher.publish`; it never imports a provider or the notifications
  module. Notifications and Reconciliation both react to the same event without knowing each other.
- Kept: a failing SMS provider cannot fail the payment — the listener catches `ChannelProviderError` and
  schedules retries (`SendNotificationCommand`), and the bus isolates handler exceptions (hard case 5).
- Kept: duplicate events are safe: `_send` checks `repository.find(payment_id, channel, event_type)` and the
  database has `UNIQUE (payment_id, channel, event_type)`; a second `PaymentCompleted` sends nothing more.
- Built in from M4-06: the in-process bus logs and swallows a handler error so it never reaches the
  publisher (pinned by `test_failing_handler_does_not_stop_the_others_and_does_not_raise`); the broker
  consumer retries 3 times and dead-letters after that.
- Limit: adding a new *channel* is still one more `_send(...)` line in `NotificationListener.handle`, not a
  new subscriber object; the Observer boundary is between payments and listeners, not between channels.
- Limit found while writing this note: in the TopUpNet callback path (`routes/callbacks.py`) the
  `ApplyBillerResult` call publishes `PaymentCompleted` inside the `with unit_of_work(...)` block, i.e.
  before that transaction commits; PayBill and RequeryRunner defer publishing until after commit. A commit
  failure after the publish would leave a notification for a payment that stayed uncommitted.

## Risks (what could go wrong with this refactoring)

- **Error in a handler.** In-process bus: logged and swallowed, so the payment is safe but later handlers in
  that publish still run. Broker: three retries then the dead-letter queue (`paylink.*.dead`); the handler
  must stay idempotent because a retried message is handled again.
- **Ordering.** In-process handlers run in subscription order, but the two channels (SMS then PUSH) are a
  fixed call order inside the listener, and broker queues deliver independently; nothing guarantees that
  Reconciliation sees an event before Notifications.
- **Duplicates.** Delivery is at-least-once. The listener deduplicates by the unique key and `find`, but once
  a row exists with status `UNDELIVERED`, a duplicate event returns early from `find` and does not retry it.
- **Loss between commit and publish.** A crash after the commit and before `publish` loses the event; the
  payment itself is correct and reconciliation still finds it (outbox is future work, ADR 0004).
- **Wrong payload.** Events are frozen dataclasses with `Decimal` amounts; the broker JSON codec must keep
  `Decimal` as a string (it does, `events/broker.py`) or amounts lose precision.
- **Subscribers must be registered.** `InProcessEventBus` with no subscribers silently does nothing; that
  is why the notifications worker subscribes its handler in `workers/notifications.py` and the
  reconciliation worker calls `register_reconciliation`.
