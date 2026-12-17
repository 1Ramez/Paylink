"""TDD feature (M3): duplicate callback handling. FR-14, US-19, hard case 6.

TopUpNet may call back twice with the same final result. The first valid callback is passed to
Payment Processing once; every later one for the same payment is ignored and logged, and never
causes a second money movement.
"""
import logging
from datetime import UTC, datetime

import pytest

from paylink.modules.biller_integration.api import BillerResult, InvalidCallback
from paylink.modules.biller_integration.application.callbacks import (
    CallbackOutcome,
    HandleCallback,
)
from paylink.modules.biller_integration.infrastructure.topupnet import parse_callback
from paylink.shared.clock import FixedClock
from tests.biller_integration.fakes import FakePaymentResults, InMemoryCallbackLog

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
SUCCESS = {"transaction_id": "TN-1", "reference": "PL-T1", "status": "success",
           "error_code": None, "message": "Top-up done."}


@pytest.fixture
def results():
    return FakePaymentResults()


@pytest.fixture
def handle(results):
    return HandleCallback(InMemoryCallbackLog(), results, FixedClock(NOW))


def test_first_success_callback_completes_the_payment(handle, results):
    outcome = handle.execute("TOPUPNET", "PL-T1", BillerResult.paid("TN-1"), SUCCESS)
    assert outcome == CallbackOutcome("PL-T1", "applied")
    assert results.calls == [("PL-T1", "PAID", "callback", None, None)]


def test_failed_callback_fails_the_payment_with_code_and_reason(handle, results):
    refused = BillerResult.refused("TN500", "Top-up refused by TopUpNet.")
    handle.execute("TOPUPNET", "PL-T2", refused, {})
    assert results.calls == [("PL-T2", "REFUSED", "callback", "TN500",
                              "Top-up refused by TopUpNet.")]


def test_second_identical_callback_is_ignored_and_logged(handle, results, caplog):
    handle.execute("TOPUPNET", "PL-T1", BillerResult.paid("TN-1"), SUCCESS)
    with caplog.at_level(logging.WARNING, logger="paylink.billers.callbacks"):
        outcome = handle.execute("TOPUPNET", "PL-T1", BillerResult.paid("TN-1"), SUCCESS)
    assert outcome == CallbackOutcome("PL-T1", "duplicate")
    assert len(results.calls) == 1
    assert "duplicate TOPUPNET callback for PL-T1 ignored" in caplog.text


def test_a_later_contradicting_callback_is_also_ignored(handle, results):
    handle.execute("TOPUPNET", "PL-T1", BillerResult.paid("TN-1"), SUCCESS)
    outcome = handle.execute("TOPUPNET", "PL-T1", BillerResult.refused("TN500", "x"), {})
    assert outcome.status == "duplicate"
    assert [c[1] for c in results.calls] == ["PAID"]


def test_same_reference_at_another_biller_is_not_a_duplicate(handle, results):
    handle.execute("TOPUPNET", "PL-T1", BillerResult.paid(), SUCCESS)
    assert handle.execute("OTHERNET", "PL-T1", BillerResult.paid(), SUCCESS).status != "duplicate"
    assert len(results.calls) == 2


def test_payment_already_final_by_requery_reports_ignored(results):
    results.final.add("PL-T3")
    handle = HandleCallback(InMemoryCallbackLog(), results, FixedClock(NOW))
    assert handle.execute("TOPUPNET", "PL-T3", BillerResult.paid(), {}).status == "ignored"


def test_only_final_results_can_arrive_by_callback(handle):
    with pytest.raises(InvalidCallback):
        handle.execute("TOPUPNET", "PL-T4", BillerResult.accepted(), {})


# ---------- reading TopUpNet's callback (signature, fields) ----------

def signed(body: bytes, secret: str = "t0p", ts: str | None = None) -> dict:
    import hashlib
    import hmac

    ts = ts or str(int(NOW.timestamp()))
    sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    return {"x-timestamp": ts, "x-signature": sig}


def test_parse_signed_success_callback():
    body = b'{"transaction_id": "TN-1", "reference": "PL-T1", "status": "success"}'
    reference, result = parse_callback(body, signed(body), "t0p", NOW)
    assert (reference, result) == ("PL-T1", BillerResult.paid("TN-1"))


def test_parse_failed_callback_keeps_the_code_and_message():
    body = (b'{"transaction_id": "TN-2", "reference": "PL-T2", "status": "failed",'
            b' "error_code": "TN404", "message": "This mobile number is not active."}')
    _, result = parse_callback(body, signed(body), "t0p", NOW)
    assert result == BillerResult.refused("TOPUPNET_TN404", "This mobile number is not active.",
                                          "TN-2")


@pytest.mark.parametrize(
    "headers",
    [{}, {"x-timestamp": "1", "x-signature": "bad"}],
)
def test_unsigned_or_badly_signed_callback_is_refused(headers):
    with pytest.raises(InvalidCallback):
        parse_callback(b'{"reference": "PL-T1", "status": "success"}', headers, "t0p", NOW)


def test_old_callback_is_refused_as_a_replay():
    body = b'{"reference": "PL-T1", "status": "success"}'
    old = str(int(NOW.timestamp()) - 3600)
    with pytest.raises(InvalidCallback):
        parse_callback(body, signed(body, ts=old), "t0p", NOW)


@pytest.mark.parametrize("body", [b"not json", b'{"reference": "PL-T1", "status": "maybe"}',
                                  b'{"status": "success"}'])
def test_malformed_callback_is_refused(body):
    with pytest.raises(InvalidCallback):
        parse_callback(body, signed(body), "t0p", NOW)
