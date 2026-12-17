"""Hard case 2 (brief 2.7): ElectroCo takes 12 seconds to answer. Required: after the 10 s
timeout the payment is Unknown, the customer sees "being processed", the money stays held and
re-queries are scheduled; it is never refunded automatically (NFR-04, US-12)."""
import time
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from mock_billers import electroco
from paylink.events.events import PaymentUnknown
from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.biller_integration.api import BillerResult
from paylink.modules.biller_integration.application.billers import BillerService
from paylink.modules.biller_integration.application.gateway import (
    BillerSettings,
    IntegrationRegistry,
)
from paylink.modules.biller_integration.infrastructure.electroco import (
    ElectroCoAdapter,
    ElectroCoIntegration,
)
from paylink.modules.payment_processing.infrastructure.wiring import pay_bill_for
from paylink.shared.auth import Actor, Role
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up
from tests.fakes.billers import FakeBillers
from tests.fakes.event_publisher import FakeEventPublisher
from tests.fakes.rules import FakeRulesProvider

pytestmark = pytest.mark.integration
METER = {"meter_number": "12345678"}


def pay(session_factory, db_session, billers, publisher):
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    outcome = pay_bill_for(session_factory, billers, publisher).execute(
        Actor(customer, Role.CUSTOMER), uuid4().hex, ELECTROCO_SERVICE_ID, METER,
        Decimal("350.00"))
    return outcome, customer


def requeries(db_session, reference):
    return db_session.execute(text(
        "SELECT q.attempt FROM payment_requery q JOIN payment p ON p.id = q.payment_id "
        "WHERE p.reference = :r"), {"r": reference}).scalars().all()


def test_timeout_makes_the_payment_unknown_and_keeps_the_money_held(session_factory,
                                                                     db_session):
    billers, publisher = FakeBillers(), FakeEventPublisher()
    billers.answer("ELECTROCO", BillerResult.timeout())
    outcome, customer = pay(session_factory, db_session, billers, publisher)
    assert (outcome.state, outcome.status_code, outcome.message) == (
        "Unknown", 202, "Your payment is being processed")
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("352.50"))
    assert isinstance(publisher.published[0], PaymentUnknown)
    assert requeries(db_session, outcome.reference) == [1]


@pytest.mark.slow
def test_real_electroco_adapter_against_a_12_second_mock(session_factory, db_session):
    mock = TestClient(electroco.create_app())
    mock.post("/_control", json={"mode": "slow", "delay_ms": 12000})

    class MockElectroCo(ElectroCoIntegration):
        def create_gateway(self, settings):
            return ElectroCoAdapter(mock)

    registry = IntegrationRegistry([MockElectroCo],
                                   {"ELECTROCO": BillerSettings("ELECTROCO", "x")})
    billers = BillerService(registry, FakeRulesProvider())  # 10 s timeout from the rules

    started = time.monotonic()
    outcome, customer = pay(session_factory, db_session, billers, FakeEventPublisher())
    elapsed = time.monotonic() - started

    assert outcome.state == "Unknown"
    assert elapsed < 11, f"took {elapsed:.1f} s"
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("352.50"))
