"""apply_biller_result: a late biller result (callback, re-query, settlement) moves a payment
waiting in SentToBiller or Unknown to its end, exactly once (FR-13, FR-14, hard case 6)."""
import logging
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.events.events import PaymentCompleted, PaymentFailed
from paylink.modules.payment_processing.api import PaymentResults
from paylink.modules.payment_processing.application.results import ApplyBillerResult
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.shared.clock import FixedClock
from tests.fakes.event_publisher import FakeEventPublisher
from tests.fakes.fees import FakeFees
from tests.fakes.wallet import FakeWallet

AT = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


class InMemoryPayments:
    def __init__(self) -> None:
        self.by_reference: dict[str, Payment] = {}
        self.saved: list[str] = []

    def add(self, payment: Payment) -> None:
        self.by_reference[payment.reference] = payment

    def lock_by_reference(self, reference: str) -> Payment | None:
        return self.by_reference.get(reference)

    def save(self, payment: Payment) -> None:
        self.saved.append(payment.state)


def make_payment(state="SentToBiller", agent_id=None) -> Payment:
    payment = Payment.initiate(
        payment_id=uuid4(), reference=f"PL-20261216-{uuid4().hex[:6].upper()}",
        payer_id=uuid4(), agent_id=agent_id, service_id=uuid4(), biller_code="TOPUPNET",
        bill_amount=Decimal("50.00"), fee_amount=Decimal("1.00"), at=AT,
    )
    for step in {"SentToBiller": ["FundsHeld", "SentToBiller"],
                 "Unknown": ["FundsHeld", "SentToBiller", "Unknown"],
                 "Completed": ["FundsHeld", "SentToBiller", "Completed"]}[state]:
        payment.move_to(step, "setup", AT)
    return payment


@pytest.fixture
def world():
    payments, publisher = InMemoryPayments(), FakeEventPublisher()
    payment = make_payment()
    payments.add(payment)
    wallet = FakeWallet({payment.payer_id: Decimal("100.00")})
    wallet.hold(payment.reference, payment.payer_id, payment.total_amount)
    results = ApplyBillerResult(payments, wallet, FakeFees(), publisher, FixedClock(AT))
    return results, payments, wallet, publisher, payment


def test_is_a_payment_results(world):
    assert isinstance(world[0], PaymentResults)


def test_paid_completes_captures_the_hold_and_records_the_fee(world):
    results, payments, wallet, publisher, payment = world
    assert results.apply_biller_result(payment.reference, "PAID", "callback", None, None) == (
        "applied"
    )
    assert payment.state == "Completed"
    assert payment.history[-1].reason == "Biller confirmed the payment (callback)"
    assert ("capture", payment.reference) in wallet.calls
    assert ("credit_fee_income", payment.reference, Decimal("1.00")) in wallet.calls
    assert payments.saved == ["Completed"]
    [event] = publisher.published
    assert isinstance(event, PaymentCompleted)
    assert (event.reference, event.amount, event.biller_code) == (
        payment.reference, Decimal("50.00"), "TOPUPNET"
    )


def test_refused_fails_releases_the_hold_and_ends_refunded(world):
    results, payments, wallet, publisher, payment = world
    results.apply_biller_result(payment.reference, "REFUSED", "callback", "TOPUPNET_TN404",
                                "This mobile number is not active.")
    assert [c.to_state for c in payment.history[-2:]] == ["Failed", "Refunded"]
    assert payment.history[-2].reason == "This mobile number is not active."
    assert ("release", payment.reference) in wallet.calls
    [event] = publisher.published
    assert isinstance(event, PaymentFailed)
    assert event.reason == "This mobile number is not active."


def test_an_unknown_payment_can_still_complete_by_requery():
    payments, publisher = InMemoryPayments(), FakeEventPublisher()
    payment = make_payment("Unknown")
    payments.add(payment)
    wallet = FakeWallet({payment.payer_id: Decimal("100.00")})
    wallet.hold(payment.reference, payment.payer_id, payment.total_amount)
    results = ApplyBillerResult(payments, wallet, FakeFees(), publisher, FixedClock(AT))
    assert results.apply_biller_result(payment.reference, "PAID", "requery", None, None) == (
        "applied"
    )
    assert payment.state == "Completed"


def test_a_second_result_is_ignored_and_logged(world, caplog):
    results, payments, wallet, publisher, payment = world
    results.apply_biller_result(payment.reference, "PAID", "callback", None, None)
    with caplog.at_level(logging.WARNING, logger="paylink.payments"):
        second = results.apply_biller_result(payment.reference, "PAID", "requery", None, None)
    assert second == "ignored"
    assert [c for c in wallet.calls if c[0] == "capture"] == [("capture", payment.reference)]
    assert len(publisher.published) == 1
    assert f"{payment.reference} is already Completed" in caplog.text


def test_unknown_reference_is_ignored(world):
    assert world[0].apply_biller_result("PL-NOPE", "PAID", "callback", None, None) == "ignored"


def test_refusal_without_a_reason_uses_the_code(world):
    results, _, _, publisher, payment = world
    results.apply_biller_result(payment.reference, "REFUSED", "callback", "E1", None)
    assert publisher.published[0].reason == "The biller refused the payment (E1)."
