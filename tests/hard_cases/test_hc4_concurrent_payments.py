"""Hard case 4 end to end (brief 2.7, NFR-01): two payments with different keys from one wallet
at the same moment, the balance covers one. Required: one Completed, one Rejected for
insufficient funds, balance never negative, one HOLD and one CAPTURE, ledger consistent."""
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
from tests.accounts_wallet.ledger_checks import assert_ledger_consistent
from tests.fakes.billers import FakeBillers
from tests.fakes.event_publisher import FakeEventPublisher
from tests.hard_cases.payments_committed import payments_factory

pytestmark = pytest.mark.integration
__all__ = ["payments_factory"]


def race(factory, customer, keys):
    billers, barrier = FakeBillers(), Barrier(len(keys), timeout=30)

    def attempt(key):
        barrier.wait()
        return pay_bill_for(factory, billers, FakeEventPublisher()).execute(
            Actor(customer, Role.CUSTOMER), key, ELECTROCO_SERVICE_ID,
            {"meter_number": "12345678"}, Decimal("350.00"))

    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        return list(pool.map(attempt, keys))


def test_two_payments_race_for_one_balance(payments_factory):
    customer = funded_customer(payments_factory, Decimal("352.50"))
    outcomes = race(payments_factory, customer, ["key-a", "key-b"])
    assert sorted(o.state for o in outcomes) == ["Completed", "Rejected"]
    rejected = next(o for o in outcomes if o.state == "Rejected")
    assert rejected.message == "Insufficient funds in the wallet."
    assert balances(payments_factory, customer) == (Decimal("0.00"), Decimal("0.00"))
    with unit_of_work(payments_factory) as session:
        types = session.execute(text(
            "SELECT type, count(*) FROM ledger_transaction WHERE type IN ('HOLD', 'CAPTURE') "
            "GROUP BY type ORDER BY type")).all()
        assert [tuple(t) for t in types] == [("CAPTURE", 1), ("HOLD", 1)]
        unaudited = session.execute(text(
            "SELECT count(*) FROM ledger_transaction t WHERE NOT EXISTS (SELECT 1 FROM "
            "audit_log_ledger_link k WHERE k.ledger_transaction_id = t.id)")).scalar_one()
        assert unaudited == 0
        assert_ledger_consistent(session)


@pytest.mark.slow
def test_fifty_payments_against_a_wallet_covering_ten(payments_factory):
    customer = funded_customer(payments_factory, Decimal("3525.00"))
    outcomes = race(payments_factory, customer, [f"key-{i}" for i in range(50)])
    states = [o.state for o in outcomes]
    assert (states.count("Completed"), states.count("Rejected")) == (10, 40)
    assert balances(payments_factory, customer) == (Decimal("0.00"), Decimal("0.00"))
