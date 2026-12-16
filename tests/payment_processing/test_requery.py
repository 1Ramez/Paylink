"""Unknown payments are re-queried after 1, 5 and 15 minutes (Command pattern, US-12): PAID
completes, REFUSED refunds, no answer schedules the next attempt, after the 3rd the payment stays
Unknown for reconciliation. Never refunded automatically while Unknown."""
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.biller_integration.api import BillerResult
from paylink.modules.payment_processing.application.requery import RequeryRunner
from paylink.modules.payment_processing.infrastructure.wiring import pay_bill_for, requery_runner
from paylink.shared.auth import Actor, Role
from paylink.shared.clock import FixedClock
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up
from tests.fakes.billers import FakeBillers
from tests.fakes.event_publisher import FakeEventPublisher
from tests.payment_processing.test_apply_biller_result import AT

pytestmark = pytest.mark.integration


@pytest.fixture
def unknown(session_factory, db_session):
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    billers, clock = FakeBillers(), FixedClock(AT)
    billers.answer("ELECTROCO", BillerResult.timeout())
    outcome = pay_bill_for(session_factory, billers, FakeEventPublisher(), clock).execute(
        Actor(customer, Role.CUSTOMER), uuid4().hex, ELECTROCO_SERVICE_ID,
        {"meter_number": "12345678"}, Decimal("350.00"))
    assert outcome.state == "Unknown"
    runner = requery_runner(session_factory, billers, FakeEventPublisher(), clock)
    return outcome.reference, customer, billers, clock, runner


def state_of(db_session, reference):
    return db_session.execute(text("SELECT state FROM payment WHERE reference = :r"),
                              {"r": reference}).scalar_one()


def attempts(db_session, reference):
    return db_session.execute(text(
        "SELECT q.attempt, q.status FROM payment_requery q JOIN payment p ON p.id = q.payment_id "
        "WHERE p.reference = :r ORDER BY q.attempt"), {"r": reference}).all()


def test_nothing_runs_before_the_first_delay(unknown, db_session):
    reference, _, billers, clock, runner = unknown
    clock.at = AT + timedelta(seconds=59)
    assert isinstance(runner, RequeryRunner) and runner.run_due() == 0
    assert [c for c in billers.calls if c[0] == "query"] == []


def test_paid_on_the_first_requery_completes(unknown, db_session):
    reference, customer, billers, clock, runner = unknown
    billers.query_answer(reference, BillerResult.paid("EC-1"))
    clock.at = AT + timedelta(minutes=1)
    assert runner.run_due() == 1
    assert state_of(db_session, reference) == "Completed"
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("0.00"))
    assert [tuple(a) for a in attempts(db_session, reference)] == [(1, "ANSWERED")]


def test_refused_on_requery_refunds(unknown, db_session):
    reference, customer, billers, clock, runner = unknown
    billers.query_answer(reference, BillerResult.refused("EC_404", "Meter not found."))
    clock.at = AT + timedelta(minutes=1)
    runner.run_due()
    assert state_of(db_session, reference) == "Refunded"
    assert balances(db_session, customer) == (Decimal("500.00"), Decimal("0.00"))


def test_three_unanswered_requeries_leave_it_unknown_and_held(unknown, db_session):
    reference, customer, billers, clock, runner = unknown
    for minutes in (1, 6, 21):  # 1, then +5, then +15
        clock.at = AT + timedelta(minutes=minutes)
        assert runner.run_due() == 1
    clock.at = AT + timedelta(hours=5)
    assert runner.run_due() == 0
    assert [tuple(a) for a in attempts(db_session, reference)] == [
        (1, "NO_ANSWER"), (2, "NO_ANSWER"), (3, "NO_ANSWER")]
    assert state_of(db_session, reference) == "Unknown"
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("352.50"))


def test_a_payment_finished_by_callback_is_not_queried(unknown, db_session, session_factory):
    from paylink.modules.payment_processing.api import payment_results_for
    from paylink.shared.db import unit_of_work

    reference, _, billers, clock, runner = unknown
    with unit_of_work(session_factory) as session:
        payment_results_for(session).apply_biller_result(reference, "PAID", "callback", None,
                                                         None)
    clock.at = AT + timedelta(minutes=1)
    assert runner.run_due() == 0
    assert [c for c in billers.calls if c[0] == "query"] == []
