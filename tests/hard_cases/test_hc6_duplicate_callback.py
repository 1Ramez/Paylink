"""Hard case 6 (brief 2.7): TopUpNet calls the callback twice with "success".

Required: the payment completes once; the second callback is ignored and logged. End to end
from the TopUpNet mock (duplicate_callback mode) to POST /callbacks/topupnet on the PayLink app,
with the real callback table. The first test counts calls on the PaymentResults fake; the
second runs the real Payment Processing and the real wallet ledger, and checks the money.
"""
import logging
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from mock_billers import topupnet
from paylink.main import app
from paylink.modules.accounts_wallet.api import wallet_for
from paylink.modules.biller_catalog.domain.seed import TOPUPNET_SERVICE_ID
from paylink.modules.biller_integration.api import BillerResultStatus
from paylink.modules.biller_integration.infrastructure.topupnet import TopUpNetAdapter
from paylink.modules.biller_integration.routes.dependencies import (
    get_callback_secret,
    get_payment_results_factory,
)
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.modules.payment_processing.infrastructure.repository import SqlPaymentRepository
from paylink.shared.db import get_session_factory
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up
from tests.biller_integration.fakes import FakePaymentResults

pytestmark = pytest.mark.integration


def test_topupnet_calls_back_twice_and_the_payment_completes_once(
    session_factory, db_session, caplog
):
    results = FakePaymentResults()
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_payment_results_factory] = (
        lambda: (lambda session, events: results)
    )
    app.dependency_overrides[get_callback_secret] = lambda: "hc6-secret"
    paylink = TestClient(app)
    mock = TestClient(topupnet.create_app(secret="hc6-secret", callback_delay_s=-1,
                                          client=paylink))
    try:
        mock.post("/_control", json={"mode": "duplicate_callback"})
        adapter = TopUpNetAdapter(mock, callback_url="http://testserver/callbacks/topupnet")
        accepted = adapter.pay("PL-HC6-1", "MOBILE_TOPUP", {"phone_number": "01012345678"},
                               Decimal("50.00"))
        assert accepted.status == BillerResultStatus.ACCEPTED

        with caplog.at_level(logging.WARNING, logger="paylink.billers.callbacks"):
            delivered = mock.post("/_callbacks/send").json()["delivered"]
    finally:
        app.dependency_overrides.clear()

    assert delivered == [[200, 200]]
    assert results.calls == [("PL-HC6-1", "PAID", "callback", None, None)]
    assert "duplicate TOPUPNET callback for PL-HC6-1 ignored" in caplog.text
    assert db_session.execute(text(
        "SELECT duplicate_count FROM biller_callback WHERE reference = 'PL-HC6-1'"
    )).scalar_one() == 1


def test_real_payment_is_charged_once_when_topupnet_calls_back_twice(
    session_factory, db_session, caplog
):
    payer = new_customer(db_session)
    top_up(db_session, payer, "100.00")
    reference = f"PL-HC6-{uuid4().hex[:6].upper()}"
    payment = Payment.initiate(
        payment_id=uuid4(), reference=reference, payer_id=payer, agent_id=None,
        service_id=TOPUPNET_SERVICE_ID, biller_code="TOPUPNET", bill_amount=Decimal("50.00"),
        fee_amount=Decimal("1.00"), at=datetime.now(UTC), idempotency_key=reference,
        request_hash="h" * 64, input_values={"phone_number": "01012345678"},
        fee_rule_id="fee00000-0000-4000-8000-000000000003", fee_rule_version=1,
    )
    wallet_for(db_session).hold(reference, payer, payment.total_amount, biller_code="TOPUPNET")
    payment.move_to("FundsHeld", "Funds held", datetime.now(UTC))
    payment.move_to("SentToBiller", "TopUpNet accepted the request", datetime.now(UTC))
    SqlPaymentRepository(db_session).add(payment)

    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_callback_secret] = lambda: "hc6-secret"
    paylink = TestClient(app)
    mock = TestClient(topupnet.create_app(secret="hc6-secret", callback_delay_s=-1,
                                          client=paylink))
    try:
        mock.post("/_control", json={"mode": "duplicate_callback"})
        adapter = TopUpNetAdapter(mock, callback_url="http://testserver/callbacks/topupnet")
        adapter.pay(reference, "MOBILE_TOPUP", {"phone_number": "01012345678"},
                    Decimal("50.00"))
        with caplog.at_level(logging.WARNING, logger="paylink.billers.callbacks"):
            delivered = mock.post("/_callbacks/send").json()["delivered"]
    finally:
        app.dependency_overrides.clear()

    assert delivered == [[200, 200]]
    assert f"duplicate TOPUPNET callback for {reference} ignored" in caplog.text
    assert db_session.execute(text("SELECT state FROM payment WHERE reference = :r"),
                              {"r": reference}).scalar_one() == "Completed"
    assert db_session.execute(text(
        "SELECT count(*) FROM payment_state_history h JOIN payment p ON p.id = h.payment_id "
        "WHERE p.reference = :r AND h.to_state = 'Completed'"), {"r": reference}).scalar_one() == 1
    # charged 51.00 once (50.00 bill + 1.00 fee), nothing left on hold
    assert balances(db_session, payer) == (Decimal("49.00"), Decimal("0.00"))
