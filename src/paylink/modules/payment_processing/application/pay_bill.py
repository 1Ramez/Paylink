"""PayBill: the Facade for paying a bill (M2 Step 5, seq-pay.puml, FR-9..FR-14, FR-17).

One entry point that runs idempotency, catalog, fee, fraud, hold, biller call and the result in
the agreed order. Three short units of work, never one open during the biller call:
  1. replay or create the payment, fraud check, hold, FundsHeld -> SentToBiller, commit;
  2. Billers.pay (the adapter enforces the timeout) with no transaction open;
  3. apply the result (capture or release, commission, final state), commit, then publish.
"""
import hashlib
import json
import secrets
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID, uuid4

from paylink.events.bus import EventPublisher
from paylink.events.events import PaymentUnknown
from paylink.modules.accounts_wallet.api import InsufficientFunds, Wallet
from paylink.modules.biller_catalog.api import AmountOutOfRange, Catalog
from paylink.modules.biller_integration.api import BillerResultStatus, Billers
from paylink.modules.fees_commissions.api import Fees
from paylink.modules.fraud_checks.api import FraudRequest, FraudService
from paylink.modules.payment_processing.application.results import ApplyBillerResult
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.shared.auth import Actor, Role
from paylink.shared.clock import Clock
from paylink.shared.errors import DomainError
from paylink.shared.money import to_money

PROCESSING = "Your payment is being processed"
FINAL = ("Completed", "Rejected", "Refunded")


class IdempotencyKeyReused(DomainError):
    def __init__(self, key: str) -> None:
        super().__init__("IDEMPOTENCY_KEY_REUSED",
                         "This Idempotency-Key was already used for a different payment.", 409,
                         {"idempotency_key": key})


class DuplicatePayment(Exception):
    """Another request with the same (initiator, Idempotency-Key) stored its payment first."""


class PaymentRepository(Protocol):
    def add(self, payment: Payment) -> None: ...
    def save(self, payment: Payment) -> None: ...
    def lock_by_reference(self, reference: str) -> Payment | None: ...
    def by_idempotency_key(self, initiator_id: UUID, key: str) -> Payment | None: ...


class RequeryScheduler(Protocol):
    def schedule(self, reference: str, biller_code: str) -> None: ...


@dataclass
class PaymentTools:
    """What one unit of work offers PayBill, all bound to the same transaction."""

    payments: PaymentRepository
    catalog: Catalog
    fees: Fees
    wallet: Wallet
    fraud: FraudService
    activity: Any = None
    requeries: "RequeryScheduler | None" = None


@dataclass(frozen=True)
class PaymentOutcome:
    payment_id: UUID
    reference: str
    state: str
    bill_amount: Decimal
    fee_amount: Decimal
    total_amount: Decimal
    message: str

    @property
    def status_code(self) -> int:
        return 201 if self.state in FINAL else 202

    @classmethod
    def of(cls, payment: Payment) -> "PaymentOutcome":
        return cls(payment.id, payment.reference, payment.state, payment.bill_amount,
                   payment.fee_amount, payment.total_amount, message_of(payment))


def message_of(payment: Payment) -> str:
    if payment.state == "Completed":
        return "Payment completed"
    if payment.state == "Rejected":
        return payment.history[-1].reason
    if payment.state in ("Failed", "Refunded"):
        return next(c.reason for c in reversed(payment.history) if c.to_state == "Failed")
    return PROCESSING


class _Collecting:
    """Holds events until the unit of work has committed."""

    def __init__(self) -> None:
        self.events: list[object] = []

    def publish(self, event: object) -> None:
        self.events.append(event)


class PayBill:
    def __init__(
        self, unit_of_work: Callable[[], AbstractContextManager[PaymentTools]], billers: Billers,
        publisher: EventPublisher, clock: Clock,
    ) -> None:
        self.unit_of_work = unit_of_work
        self.billers = billers
        self.publisher = publisher
        self.clock = clock

    def execute(
        self, actor: Actor, idempotency_key: str, service_id: UUID,
        input_values: dict[str, str], bill_amount: Decimal, customer_id: UUID | None = None,
    ) -> PaymentOutcome:
        payer_id, agent_id = _payer_of(actor, customer_id)
        bill_amount = to_money(bill_amount)
        fingerprint = _fingerprint(service_id, input_values, bill_amount, payer_id)

        try:
            with self.unit_of_work() as tools:
                existing = tools.payments.by_idempotency_key(actor.user_id, idempotency_key)
                if existing is not None:
                    return _replay(existing, fingerprint, idempotency_key)
                service = _validated_service(tools.catalog, service_id, input_values,
                                             bill_amount)
                payment = self._start(tools, actor, idempotency_key, fingerprint, service,
                                      input_values, bill_amount, payer_id, agent_id)
        except DuplicatePayment:
            # Lost the race to an identical request: our hold was rolled back with the insert.
            # Answer with the winner's payment as it is now (it may still be at the biller).
            with self.unit_of_work() as tools:
                existing = tools.payments.by_idempotency_key(actor.user_id, idempotency_key)
            return _replay(existing, fingerprint, idempotency_key)
        if payment.state == "Rejected":
            return PaymentOutcome.of(payment)

        result = self.billers.pay(payment.reference, service, input_values, bill_amount)
        return self._finish(payment.reference, payment.biller_code, result)

    def _start(self, tools, actor, key, fingerprint, service, input_values, bill_amount,
               payer_id, agent_id) -> Payment:
        now = self.clock.now()
        quote = tools.fees.quote(service.service_id, service.biller_code, service.category,
                                 bill_amount, now)
        payment = Payment.initiate(
            payment_id=uuid4(), reference=_new_reference(now), payer_id=payer_id,
            agent_id=agent_id, service_id=service.service_id, biller_code=service.biller_code,
            bill_amount=bill_amount, fee_amount=quote.fee, at=now, initiator_id=actor.user_id,
            idempotency_key=key, request_hash=fingerprint, input_values=input_values,
            fee_rule_id=quote.rule_id, fee_rule_version=quote.rule_version,
            promotion_id=quote.promotion_id,
        )
        decision = tools.fraud.check(FraudRequest(payer_id, bill_amount, service.min_amount,
                                                  service.max_amount))
        if not decision.allowed:
            payment.move_to("Rejected", decision.reason or decision.code or "Rejected", now)
            tools.payments.add(payment)
            return payment
        try:
            tools.wallet.hold(payment.reference, payer_id, payment.total_amount,
                              biller_code=service.biller_code)
        except InsufficientFunds:
            payment.move_to("Rejected", "Insufficient funds in the wallet.", now)
            tools.payments.add(payment)
            return payment
        payment.move_to("FundsHeld", "Funds held in the wallet", now)
        payment.move_to("SentToBiller", f"Sent to {service.biller_code}", now)
        tools.payments.add(payment)
        return payment

    def _finish(self, reference: str, biller_code: str, result) -> PaymentOutcome:
        events = _Collecting()
        with self.unit_of_work() as tools:
            payment = tools.payments.lock_by_reference(reference)
            if result.status == BillerResultStatus.PAID:
                ApplyBillerResult(tools.payments, tools.wallet, tools.fees, events,
                                  self.clock).apply_biller_result(reference, "PAID", "direct",
                                                                  None, None)
            elif result.status == BillerResultStatus.REFUSED:
                ApplyBillerResult(tools.payments, tools.wallet, tools.fees, events,
                                  self.clock).apply_biller_result(
                    reference, "REFUSED", "direct", result.code, result.reason)
            elif result.status == BillerResultStatus.TIMEOUT and payment.awaits_biller_result \
                    and payment.state == "SentToBiller":
                now = self.clock.now()
                payment.move_to("Unknown", "The biller did not answer in time", now)
                tools.payments.save(payment)
                events.publish(PaymentUnknown(payment.id, reference, payment.payer_id,
                                              biller_code, payment.bill_amount, now))
                if tools.requeries is not None:
                    tools.requeries.schedule(reference, biller_code)
            payment = tools.payments.lock_by_reference(reference)
        for event in events.events:  # only after the commit succeeded
            self.publisher.publish(event)
        return PaymentOutcome.of(payment)


def _replay(existing: Payment, fingerprint: str, key: str) -> PaymentOutcome:
    if existing.request_hash != fingerprint:
        raise IdempotencyKeyReused(key)
    return PaymentOutcome.of(existing)


def _validated_service(catalog: Catalog, service_id: UUID, input_values: dict[str, str],
                       amount: Decimal):
    """Unknown or disabled service and bad inputs fail before any payment row exists. An amount
    outside the limits goes on to the fraud chain, which records a Rejected payment (FR-18)."""
    try:
        return catalog.validate_payment(service_id, input_values, amount)
    except AmountOutOfRange:
        return catalog.get_service(service_id)


def _payer_of(actor: Actor, customer_id: UUID | None) -> tuple[UUID, UUID | None]:
    if actor.role == Role.CUSTOMER:
        return actor.user_id, None
    if actor.role == Role.AGENT:
        if customer_id is None:
            raise DomainError("CUSTOMER_REQUIRED",
                              "An agent must give the customer_id of the customer paying.", 422)
        return customer_id, actor.user_id
    raise DomainError("FORBIDDEN", "Only customers and agents can pay bills.", 403)


def _fingerprint(service_id: UUID, input_values: dict[str, str], amount: Decimal,
                 payer_id: UUID) -> str:
    canonical = json.dumps({"service_id": str(service_id), "input_values": input_values,
                            "bill_amount": str(amount), "payer_id": str(payer_id)},
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _new_reference(now) -> str:
    return f"PL-{now:%Y%m%d}-{secrets.token_hex(4).upper()}"
