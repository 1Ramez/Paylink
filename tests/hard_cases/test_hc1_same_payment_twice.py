"""Hard case 1 (brief 2.7): the customer's app sends the same payment twice (double tap, retry
after a network error). Required: one payment, one hold, one biller call; the repeat gets the
first payment back, not a second charge (NFR-01, decision 5)."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import text

from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.payment_processing.infrastructure.wiring import pay_bill_for
from paylink.shared.auth import Actor, Role
from paylink.shared.db import unit_of_work
from tests.accounts_wallet.committed import balances, funded_customer
from tests.fakes.billers import FakeBillers
from tests.fakes.event_publisher import FakeEventPublisher
from tests.hard_cases.payments_committed import payments_factory

pytestmark = pytest.mark.integration
__all__ = ["payments_factory"]
METER = {"meter_number": "12345678"}


def pay(factory, billers, customer, key):
    return pay_bill_for(factory, billers, FakeEventPublisher()).execute(
        Actor(customer, Role.CUSTOMER), key, ELECTROCO_SERVICE_ID, METER, Decimal("350.00"))


def counts(factory, customer):
    with unit_of_work(factory) as session:
        return session.execute(text(
            "SELECT (SELECT count(*) FROM payment WHERE payer_id = :c), "
            "(SELECT count(*) FROM ledger_transaction WHERE type = 'HOLD')"), {"c": customer}
        ).one()


def test_sequential_repeat_returns_the_stored_first_result(payments_factory):
    customer = funded_customer(payments_factory, Decimal("1000.00"))
    billers = FakeBillers()
    first = pay(payments_factory, billers, customer, "tap-1")
    second = pay(payments_factory, billers, customer, "tap-1")
    assert second == first and first.state == "Completed"
    assert tuple(counts(payments_factory, customer)) == (1, 1)
    assert balances(payments_factory, customer) == (Decimal("647.50"), Decimal("0.00"))


def test_twenty_identical_requests_at_once_pay_once(payments_factory):
    customer = funded_customer(payments_factory, Decimal("1000.00"))
    billers = FakeBillers()
    barrier = Barrier(20, timeout=30)

    def attempt(_):
        barrier.wait()
        return pay(payments_factory, billers, customer, "same-key")

    with ThreadPoolExecutor(max_workers=20) as pool:
        outcomes = list(pool.map(attempt, range(20)))

    assert len({o.payment_id for o in outcomes}) == 1
    assert len({o.reference for o in outcomes}) == 1
    assert [c for c in billers.calls if c[0] == "pay"] == [
        ("pay", outcomes[0].reference, "ELECTROCO", Decimal("350.00"))]
    assert tuple(counts(payments_factory, customer)) == (1, 1)
    assert balances(payments_factory, customer) == (Decimal("647.50"), Decimal("0.00"))
    # a repeat that arrived while the first was at the biller saw it in progress
    assert {o.state for o in outcomes} <= {"Completed", "SentToBiller"}
    assert pay(payments_factory, billers, customer, "same-key").state == "Completed"
