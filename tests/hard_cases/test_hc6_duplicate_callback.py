"""Hard case 6 (brief 2.7): TopUpNet calls the callback twice with "success".

Required: the payment completes once; the second callback is ignored and logged. End to end
from the TopUpNet mock (duplicate_callback mode) to POST /callbacks/topupnet on the PayLink app,
with the real callback table. Payment Processing is the PaymentResults fake until M2's exists.
"""
import logging
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from mock_billers import topupnet
from paylink.main import app
from paylink.modules.biller_integration.api import BillerResultStatus
from paylink.modules.biller_integration.infrastructure.topupnet import TopUpNetAdapter
from paylink.modules.biller_integration.routes.dependencies import (
    get_callback_secret,
    get_payment_results_factory,
)
from paylink.shared.db import get_session_factory
from tests.biller_integration.fakes import FakePaymentResults

pytestmark = pytest.mark.integration


def test_topupnet_calls_back_twice_and_the_payment_completes_once(
    session_factory, db_session, caplog
):
    results = FakePaymentResults()
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_payment_results_factory] = lambda: (lambda session: results)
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
